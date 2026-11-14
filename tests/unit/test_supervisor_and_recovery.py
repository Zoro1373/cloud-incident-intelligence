"""Unit and Integration Tests for Phase 4:
Independent Security & Recovery Supervisor, Human Approvals, Snapshots, Rollback, and Emergency Stops.

Tests:
1. test_deterministic_risk_policy_prevents_llm_downgrade_and_elevates_unknown
2. test_level_1_action_auto_approved_in_dev_environment
3. test_action_ticket_hmac_signature_tampering_and_replay_blocked
4. test_level_2_approval_workflow_snapshot_execution_and_verification_scenario_4
5. test_level_3_approval_enforces_security_approver_role_and_typed_confirmation
6. test_approval_timeout_expiration_escalates_and_never_auto_approves
7. test_failed_remediation_triggers_automatic_snapshot_rollback_scenario_5
8. test_per_incident_emergency_stop_halts_execution
9. test_global_system_emergency_stop_killswitch
10. test_audit_hash_chain_integrity_across_supervisor_and_rollback_events
"""

from datetime import datetime, timedelta, timezone
import uuid
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from backend.app.core.security import UserRole, create_access_token
from backend.app.db.models.action import ActionModel
from backend.app.db.models.approval import ApprovalModel
from backend.app.db.models.incident import IncidentModel
from backend.app.db.models.recovery import RecoveryPointModel
from backend.app.db.session import get_db_session, init_db
from backend.app.main import app
from backend.app.schemas.action import compute_canonical_parameters_hash
from backend.app.services.audit.hash_chain import AuditHashChainService
from supervisor.app.controls.emergency_stop import (
    EmergencyStopActiveError,
    emergency_stop_controller,
)
from supervisor.app.executor.runner import ActionExecutor, MissingRecoveryPointError
from supervisor.app.policy.table import (
    DETERMINISTIC_TOOL_RISK_TABLE,
    evaluate_deterministic_risk_level,
)
from supervisor.app.signer.ticket_signer import (
    ActionTicket,
    ParameterTamperingError,
    TicketExpiredError,
    TicketReplayError,
    TicketSignatureError,
    TicketSigner,
)
from supervisor.app.snapshot.manager import SnapshotRecoveryManager
from supervisor.app.service import (
    ApprovalExpiredError,
    L3ConfirmationError,
    ParameterHashMismatchError,
    PermissionDeniedError,
    SupervisorService,
)


@pytest.fixture
async def async_engine():
    """Create an isolated, in-memory SQLite engine for testing."""
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    await init_db(engine)
    yield engine
    await engine.dispose()


@pytest.fixture
async def db_session(async_engine):
    """Provide an AsyncSession bound to the in-memory SQLite engine."""
    session_maker = async_sessionmaker(
        bind=async_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    async with session_maker() as session:
        yield session


@pytest.fixture(autouse=True)
def reset_killswitches():
    """Ensure emergency stops are reset before and after each test."""
    emergency_stop_controller.reset_stops()
    yield
    emergency_stop_controller.reset_stops()


def test_deterministic_risk_policy_prevents_llm_downgrade_and_elevates_unknown():
    """1. Verify policy table prevents LLM downgrade, defaults unknown tools to L3, and elevates NONE_DOCUMENTED."""
    # LLM proposes Level 0 on Level 2 tool (kubectl_rollout_undo) -> Monotonic policy forces Level 2
    level = evaluate_deterministic_risk_level(
        tool_name="kubectl_rollout_undo",
        proposed_risk_level=0,
        recovery_mechanism="STATE_EXPORT",
    )
    assert level == 2

    # Unknown tool -> defaults strictly to Level 3
    unknown_level = evaluate_deterministic_risk_level(
        tool_name="destroy_untrusted_cluster",
        proposed_risk_level=1,
        recovery_mechanism="STATE_EXPORT",
    )
    assert unknown_level == 3

    # LLM proposes higher caution (Level 3 on Level 2 tool) -> Monotonic safety accepts higher risk level
    cautious_level = evaluate_deterministic_risk_level(
        tool_name="patch_pod_memory_limit",
        proposed_risk_level=3,
        recovery_mechanism="STATE_EXPORT",
    )
    assert cautious_level == 3

    # Recovery mechanism NONE_DOCUMENTED -> Forces Level 3 regardless of tool default
    irreversible_level = evaluate_deterministic_risk_level(
        tool_name="patch_pod_memory_limit",
        proposed_risk_level=1,
        recovery_mechanism="NONE_DOCUMENTED",
    )
    assert irreversible_level == 3


@pytest.mark.asyncio
async def test_level_1_action_auto_approved_in_dev_environment(db_session: AsyncSession):
    """2. Verify Level 1 action in dev is auto-approved, ticketed, executed, and verified without human gating."""
    incident = IncidentModel(
        id="INC-2026-0071",
        source="ALERT",
        title="Prometheus scrape timeouts on checkout-api",
        description="Scrape targets timing out",
        cloud_provider="k8s-sim",
        service="checkout-api",
        environment="dev",
        severity="SEV3",
        state="INVESTIGATING",
        symptoms=["scrape timeout"],
    )
    db_session.add(incident)

    params = {"target": "checkout-api-metrics", "job": "checkout-metrics"}
    action = ActionModel(
        id="ACT-0071-L1",
        incident_id="INC-2026-0071",
        proposed_by="A10",
        tool="silence_duplicate_symptom_alerts",
        parameters=params,
        target_resources=["alertmanager/production"],
        rationale="Silence repetitive alerts during investigation",
        risk_level=1,
        idempotency_key="idemp-act-0071-silence",
        recovery_mechanism="REVERSE_OPERATION",
        status="PROPOSED",
        parameters_hash=compute_canonical_parameters_hash(params),
    )
    db_session.add(action)
    await db_session.flush()

    supervisor = SupervisorService()
    result = await supervisor.evaluate_and_register_proposal(db_session, action, environment="dev")

    assert result["auto_approved"] is True
    assert result["risk_level"] == 1
    assert action.status == "SUCCEEDED"
    assert incident.state == "RESOLVED"
    assert incident.verification_status == "PASSED"


def test_action_ticket_hmac_signature_tampering_and_replay_blocked():
    """3. Verify ActionTicket HMAC forgery is rejected, TOCTOU parameter tampering is caught, and replay is blocked."""
    signer = TicketSigner(signing_key="super-secret-supervisor-signing-key-32chars!")
    params = {"deployment": "checkout-api", "target_revision": "41"}
    targets = ["deployment/checkout-api"]

    ticket = signer.issue_ticket(
        action_id="ACT-0072",
        incident_id="INC-2026-0072",
        tool="kubectl_rollout_undo",
        parameters=params,
        target_resources=targets,
        validity_seconds=300,
    )

    # 1. Signature forgery check
    forged_ticket = ticket.model_copy(update={"signature": "0123456789abcdef" * 4})
    with pytest.raises(TicketSignatureError):
        signer.verify_and_consume_ticket(forged_ticket, params)

    # 2. TOCTOU Parameter tampering check (ticket hash vs actual params)
    tampered_params = {"deployment": "checkout-api", "target_revision": "99"}
    with pytest.raises(ParameterTamperingError):
        signer.verify_and_consume_ticket(ticket, tampered_params)

    # 3. Legitimate verification succeeds
    consumed = signer.verify_and_consume_ticket(ticket, params)
    assert consumed is True

    # 4. Anti-Replay check: presenting the same ticket a second time fails
    with pytest.raises(TicketReplayError):
        signer.verify_and_consume_ticket(ticket, params)


@pytest.mark.asyncio
async def test_level_2_approval_workflow_snapshot_execution_and_verification_scenario_4(db_session: AsyncSession):
    """4. Demo Scenario 4: L2 rollout undo requires approval, binds hash, captures snapshot, executes, and resolves."""
    incident = IncidentModel(
        id="INC-2026-0074",
        source="ALERT",
        title="CrashLoopBackOff after deployment 7f3a",
        description="DB_POOL_MAX reduced to 20 causing saturation",
        cloud_provider="k8s-sim",
        service="checkout-api",
        environment="production",
        severity="SEV2",
        state="INVESTIGATING",
        symptoms=["503 Service Unavailable"],
    )
    db_session.add(incident)

    params = {"deployment": "checkout-api", "namespace": "default", "target_revision": "41"}
    params_hash = compute_canonical_parameters_hash(params)
    action = ActionModel(
        id="ACT-0074-UNDO",
        incident_id="INC-2026-0074",
        proposed_by="A04",
        tool="kubectl_rollout_undo",
        parameters=params,
        target_resources=["deployment/checkout-api"],
        rationale="Roll back to revision 41 to restore database connection pool size",
        risk_level=2,
        idempotency_key="idemp-0074-rollout-undo",
        recovery_mechanism="STATE_EXPORT",
        status="PROPOSED",
        parameters_hash=params_hash,
    )
    db_session.add(action)
    await db_session.flush()

    supervisor = SupervisorService()
    prop_res = await supervisor.evaluate_and_register_proposal(db_session, action, environment="production")

    assert prop_res["status"] == "AWAITING_APPROVAL"
    assert prop_res["risk_level"] == 2
    approval_id = prop_res["approval_id"]

    # Verify Approval in DB
    appr_stmt = select(ApprovalModel).where(ApprovalModel.id == approval_id)
    appr = (await db_session.execute(appr_stmt)).scalars().first()
    assert appr is not None
    assert appr.parameters_hash == params_hash

    # Engineer approves action via API
    async def override_get_db_session():
        yield db_session

    app.dependency_overrides[get_db_session] = override_get_db_session

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        eng_token = create_access_token(username="alice_sre", role=UserRole.ENGINEER)
        headers = {"Authorization": f"Bearer {eng_token}"}

        resp = await client.post(
            f"/api/v1/approvals/{approval_id}/decision",
            headers=headers,
            json={
                "decision": "APPROVED",
                "comment": "Verified revision 41 is the stable release; approving rollback",
                "parameters_hash": params_hash,
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["decision"] == "APPROVED"
        assert data["action_status"] == "SUCCEEDED"

    app.dependency_overrides.clear()

    # Verify pre-action snapshot was captured in DB
    snap_stmt = select(RecoveryPointModel).where(RecoveryPointModel.action_id == action.id)
    snapshot = (await db_session.execute(snap_stmt)).scalars().first()
    assert snapshot is not None
    assert snapshot.id.startswith("SNP-")
    assert snapshot.verified_restorable is True

    # Verify incident reached RESOLVED
    await db_session.refresh(incident)
    assert incident.state == "RESOLVED"
    assert incident.verification_status == "PASSED"


@pytest.mark.asyncio
async def test_level_3_approval_enforces_security_approver_role_and_typed_confirmation(db_session: AsyncSession):
    """5. Verify Level 3 actions reject engineer role (403), require typed resource confirmation, and succeed with security_approver."""
    incident = IncidentModel(
        id="INC-2026-0075",
        source="ALERT",
        title="Compromised IAM deployer access key detected",
        description="Impossible travel and credential stuffing on deployer key",
        cloud_provider="aws",
        service="iam",
        environment="production",
        severity="SEV1",
        state="INVESTIGATING",
        symptoms=["impossible travel"],
    )
    db_session.add(incident)

    params = {"principal": "svc-checkout-deployer", "access_key_id": "AKIAIOSFODNN7EXAMPLE"}
    params_hash = compute_canonical_parameters_hash(params)
    action = ActionModel(
        id="ACT-0075-REVOKE",
        incident_id="INC-2026-0075",
        proposed_by="A08",
        tool="revoke_iam_access_key",
        parameters=params,
        target_resources=["iam/key/AKIAIOSFODNN7EXAMPLE"],
        rationale="Revoke leaked IAM access key to halt active credential abuse",
        risk_level=3,
        idempotency_key="idemp-0075-revoke-key",
        recovery_mechanism="NONE_DOCUMENTED",
        status="PROPOSED",
        parameters_hash=params_hash,
    )
    db_session.add(action)
    await db_session.flush()

    supervisor = SupervisorService()
    prop_res = await supervisor.evaluate_and_register_proposal(db_session, action, environment="production")
    approval_id = prop_res["approval_id"]
    assert prop_res["risk_level"] == 3

    async def override_get_db_session():
        yield db_session

    app.dependency_overrides[get_db_session] = override_get_db_session

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        eng_token = create_access_token(username="dev_engineer", role=UserRole.ENGINEER)
        sec_token = create_access_token(username="sec_director", role=UserRole.SECURITY_APPROVER)

        # 1. Engineer role attempt -> 403 Forbidden
        eng_res = await client.post(
            f"/api/v1/approvals/{approval_id}/decision",
            headers={"Authorization": f"Bearer {eng_token}"},
            json={"decision": "APPROVED", "parameters_hash": params_hash},
        )
        assert eng_res.status_code == 403

        # 2. Security approver without typed confirmed_target_resource -> 400 Bad Request
        missing_typed_res = await client.post(
            f"/api/v1/approvals/{approval_id}/decision",
            headers={"Authorization": f"Bearer {sec_token}"},
            json={"decision": "APPROVED", "parameters_hash": params_hash},
        )
        assert missing_typed_res.status_code == 400
        assert "explicit typed target confirmation" in missing_typed_res.json()["detail"]

        # 3. Security approver with matching hash AND typed confirmed target resource -> 200 OK
        valid_res = await client.post(
            f"/api/v1/approvals/{approval_id}/decision",
            headers={"Authorization": f"Bearer {sec_token}"},
            json={
                "decision": "APPROVED",
                "parameters_hash": params_hash,
                "confirm_resource_name": "iam/key/AKIAIOSFODNN7EXAMPLE",
                "comment": "Confirmed unauthorized use from foreign IP; revoking key",
            },
        )
        assert valid_res.status_code == 200
        data = valid_res.json()
        assert data["decision"] == "APPROVED"
        assert data["action_status"] == "SUCCEEDED"

    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_approval_timeout_expiration_escalates_and_never_auto_approves(db_session: AsyncSession):
    """6. Verify expired approval requests escalate to on-call, deny action, and reject late approvals with HTTP 409."""
    incident = IncidentModel(
        id="INC-2026-0076",
        source="ALERT",
        title="Unattended memory leak on payment service",
        description="Pods leaking memory",
        cloud_provider="k8s-sim",
        service="payment-service",
        environment="production",
        severity="SEV2",
        state="AWAITING_APPROVAL",
        symptoms=["OOMKilled"],
    )
    db_session.add(incident)

    params = {"deployment": "payment-service", "memory_limit": "2Gi"}
    params_hash = compute_canonical_parameters_hash(params)
    action = ActionModel(
        id="ACT-0076-PATCH",
        incident_id="INC-2026-0076",
        proposed_by="A04",
        tool="patch_pod_memory_limit",
        parameters=params,
        target_resources=["deployment/payment-service"],
        rationale="Bump memory limit to relieve immediate OOM pressure",
        risk_level=2,
        idempotency_key="idemp-0076-patch-mem",
        recovery_mechanism="STATE_EXPORT",
        status="AWAITING_APPROVAL",
        parameters_hash=params_hash,
    )
    db_session.add(action)

    # Set expires_at in the past (expired 15 minutes ago)
    past_time = datetime.now(timezone.utc) - timedelta(minutes=15)
    approval = ApprovalModel(
        id="APR-0076-EXP",
        action_id=action.id,
        requested_at=past_time - timedelta(minutes=15),
        parameters_hash=params_hash,
        expires_at=past_time,
    )
    db_session.add(approval)
    await db_session.flush()

    async def override_get_db_session():
        yield db_session

    app.dependency_overrides[get_db_session] = override_get_db_session

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        eng_token = create_access_token(username="late_engineer", role=UserRole.ENGINEER)
        headers = {"Authorization": f"Bearer {eng_token}"}

        resp = await client.post(
            f"/api/v1/approvals/APR-0076-EXP/decision",
            headers=headers,
            json={"decision": "APPROVED", "parameters_hash": params_hash},
        )
        assert resp.status_code == 409
        assert "expired" in resp.json()["detail"].lower()

    app.dependency_overrides.clear()

    # Verify DB state: approval EXPIRED, action DENIED, incident ESCALATED
    await db_session.refresh(approval)
    await db_session.refresh(action)
    await db_session.refresh(incident)

    assert approval.decision == "EXPIRED"
    assert action.status == "DENIED"
    assert incident.state == "ESCALATED"


@pytest.mark.asyncio
async def test_failed_remediation_triggers_automatic_snapshot_rollback_scenario_5(db_session: AsyncSession):
    """7. Demo Scenario 5: When approved remediation degrades health, verification halts and executes automated rollback."""
    incident = IncidentModel(
        id="INC-2026-0077",
        source="ALERT",
        title="High error rates following database configuration change",
        description="Misconfigured max_connections parameter",
        cloud_provider="k8s-sim",
        service="checkout-api",
        environment="production",
        severity="SEV1",
        state="INVESTIGATING",
        symptoms=["Connection pool timeout"],
    )
    db_session.add(incident)

    # simulate_regression=True injected into parameters to test post-action rollback
    params = {
        "deployment": "checkout-api",
        "target_revision": "42-bad",
        "simulate_regression": True,
    }
    params_hash = compute_canonical_parameters_hash(params)
    action = ActionModel(
        id="ACT-0077-ROLLBACK-TEST",
        incident_id="INC-2026-0077",
        proposed_by="A04",
        tool="kubectl_rollout_undo",
        parameters=params,
        target_resources=["deployment/checkout-api"],
        rationale="Apply revision 42-bad (injected failure test)",
        risk_level=2,
        idempotency_key="idemp-0077-bad-rollout",
        recovery_mechanism="STATE_EXPORT",
        status="PROPOSED",
        parameters_hash=params_hash,
    )
    db_session.add(action)
    await db_session.flush()

    supervisor = SupervisorService()
    prop_res = await supervisor.evaluate_and_register_proposal(db_session, action, environment="production")
    approval_id = prop_res["approval_id"]

    # Approve action
    decision_res = await supervisor.handle_approval_decision(
        session=db_session,
        approval_id=approval_id,
        decision="APPROVED",
        approver_user="oncall_sre",
        user_role="engineer",
        parameters_hash=params_hash,
        comment="Proceeding with rollout",
    )

    # Verify verification failed and automated rollback was executed
    assert decision_res["verification"]["verified"] is False
    assert decision_res["verification"]["rolled_back"] is True
    assert decision_res["action_status"] == "ROLLED_BACK"

    # Verify action and incident in DB
    await db_session.refresh(action)
    await db_session.refresh(incident)
    assert action.status == "ROLLED_BACK"
    assert incident.verification_status == "FAILED"
    assert incident.state == "ROLLING_BACK"


@pytest.mark.asyncio
async def test_per_incident_emergency_stop_halts_execution(db_session: AsyncSession):
    """8. Verify POST /api/v1/incidents/{id}/stop transitions incident to HALTED and blocks executor."""
    incident = IncidentModel(
        id="INC-2026-0078",
        source="ALERT",
        title="Rogue scaling storm detected",
        description="Rapid HPA oscillations",
        cloud_provider="k8s-sim",
        service="checkout-api",
        environment="staging",
        severity="SEV2",
        state="INVESTIGATING",
        symptoms=["Pod thrashing"],
    )
    db_session.add(incident)

    params = {"deployment": "checkout-api", "target_max_replicas": 50}
    action = ActionModel(
        id="ACT-0078-HALT",
        incident_id="INC-2026-0078",
        proposed_by="A06",
        tool="adjust_hpa_max_replicas",
        parameters=params,
        target_resources=["hpa/checkout-api-hpa"],
        rationale="Scale up pods",
        risk_level=2,
        idempotency_key="idemp-0078-scale",
        recovery_mechanism="STATE_EXPORT",
        status="AWAITING_APPROVAL",
        parameters_hash=compute_canonical_parameters_hash(params),
    )
    db_session.add(action)
    await db_session.flush()

    async def override_get_db_session():
        yield db_session

    app.dependency_overrides[get_db_session] = override_get_db_session

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        eng_token = create_access_token(username="incident_commander", role=UserRole.ENGINEER)
        stop_res = await client.post(
            f"/api/v1/incidents/INC-2026-0078/stop?reason=Uncontrolled+pod+thrashing+detected",
            headers={"Authorization": f"Bearer {eng_token}"},
        )
        assert stop_res.status_code == 200
        data = stop_res.json()
        assert data["state"] == "HALTED"
        assert data["actions_halted"] >= 1

    app.dependency_overrides.clear()

    # Verify incident and action state in DB
    await db_session.refresh(incident)
    await db_session.refresh(action)
    assert incident.state == "HALTED"
    assert action.status == "HALTED"

    # Verify ActionExecutor refuses execution
    executor = ActionExecutor()
    ticket = TicketSigner().issue_ticket(
        action_id=action.id,
        incident_id=incident.id,
        tool=action.tool,
        parameters=params,
        target_resources=action.target_resources,
    )
    with pytest.raises(EmergencyStopActiveError):
        await executor.execute_action(db_session, ticket, action)


@pytest.mark.asyncio
async def test_global_system_emergency_stop_killswitch(db_session: AsyncSession):
    """9. Verify POST /api/v1/system/stop halts execution platform-wide until administrative reset."""
    async def override_get_db_session():
        yield db_session

    app.dependency_overrides[get_db_session] = override_get_db_session

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        admin_token = create_access_token(username="chief_security_officer", role=UserRole.ADMIN)
        headers = {"Authorization": f"Bearer {admin_token}"}

        # 1. Trigger global stop
        stop_res = await client.post("/api/v1/system/stop?reason=Suspected+infrastructure+wide+breach", headers=headers)
        assert stop_res.status_code == 200
        assert stop_res.json()["global_killswitch_active"] is True
        assert emergency_stop_controller.global_killswitch_active is True

        # 2. Verify ActionExecutor blocks actions across ANY incident
        executor = ActionExecutor()
        ticket = TicketSigner().issue_ticket(
            action_id="ACT-GLOBAL-HALT",
            incident_id="INC-ANY-9999",
            tool="kubectl_rollout_undo",
            parameters={"test": True},
            target_resources=["test"],
        )
        fake_action = ActionModel(
            id="ACT-GLOBAL-HALT",
            incident_id="INC-ANY-9999",
            proposed_by="A04",
            tool="kubectl_rollout_undo",
            parameters={"test": True},
            target_resources=["test"],
            rationale="Test",
            risk_level=2,
            idempotency_key="idemp-fake",
            recovery_mechanism="STATE_EXPORT",
            status="AWAITING_APPROVAL",
            parameters_hash=compute_canonical_parameters_hash({"test": True}),
        )
        with pytest.raises(EmergencyStopActiveError):
            await executor.execute_action(db_session, ticket, fake_action)

        # 3. Reset stop
        reset_res = await client.post("/api/v1/system/reset-stop", headers=headers)
        assert reset_res.status_code == 200
        assert reset_res.json()["global_killswitch_active"] is False
        assert emergency_stop_controller.global_killswitch_active is False

    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_audit_hash_chain_integrity_across_supervisor_and_rollback_events(db_session: AsyncSession):
    """10. Verify SHA-256 tamper-evident hash chain remains fully unbroken across supervisor proposal, approval, snapshot, and rollback."""
    audit_service = AuditHashChainService()

    incident = IncidentModel(
        id="INC-2026-0080",
        source="ALERT",
        title="Database lock contention in checkout-api",
        description="Deadlocks and query queues",
        cloud_provider="k8s-sim",
        service="checkout-api",
        environment="staging",
        severity="SEV2",
        state="INVESTIGATING",
        symptoms=["Deadlock detected"],
    )
    db_session.add(incident)

    params = {"service": "checkout-api", "simulate_regression": True}
    params_hash = compute_canonical_parameters_hash(params)
    action = ActionModel(
        id="ACT-0080-CHAIN",
        incident_id="INC-2026-0080",
        proposed_by="A03",
        tool="kubectl_rollout_undo",
        parameters=params,
        target_resources=["deployment/checkout-api"],
        rationale="Test complete audit hash chain across supervisor workflow",
        risk_level=2,
        idempotency_key="idemp-0080-chain",
        recovery_mechanism="STATE_EXPORT",
        status="PROPOSED",
        parameters_hash=params_hash,
    )
    db_session.add(action)
    await db_session.flush()

    supervisor = SupervisorService(audit_service=audit_service)

    # 1. Propose action
    prop_res = await supervisor.evaluate_and_register_proposal(db_session, action, environment="staging")
    approval_id = prop_res["approval_id"]

    # 2. Approve action (triggers snapshot, ticket signing, execution, verification, and automated rollback)
    await supervisor.handle_approval_decision(
        session=db_session,
        approval_id=approval_id,
        decision="APPROVED",
        approver_user="audit_auditor",
        user_role="engineer",
        parameters_hash=params_hash,
        comment="Audited test approval",
    )

    await db_session.commit()

    # 3. Verify cryptographic hash chain integrity across all logged events
    integrity_result = await audit_service.verify_chain_integrity(db_session)
    assert integrity_result.valid is True
    assert integrity_result.broken_at_seq is None
    assert integrity_result.total_records >= 4

