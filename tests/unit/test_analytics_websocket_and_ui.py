"""Unit and Integration Tests for Phase 6:
Monitoring, Dashboard Analytics, Role Token Issuance, Action History, WebSocket Telemetry, and UI Completeness.

Tests:
1. test_auth_token_endpoint_issues_valid_role_scoped_jwts
2. test_analytics_summary_aggregates_incidents_actions_rollbacks_and_mttr
3. test_actions_list_endpoint_returns_actions_and_snapshots_for_incident
4. test_websocket_incident_stream_connect_and_broadcast
5. test_frontend_components_and_pages_exist_and_complete
6. test_dashboard_workflow_incident_to_approval_and_snapshot_visibility
7. test_dashboard_workflow_confirm_resolution_updates_analytics_verified_memories
8. test_analytics_endpoint_enforces_rbac_authentication
"""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from backend.app.api.websocket import incident_ws_manager
from backend.app.core.security import UserRole, decode_access_token
from backend.app.db.models.action import ActionModel
from backend.app.db.models.incident import IncidentModel
from backend.app.db.models.recovery import RecoveryPointModel
from backend.app.db.models.report import AgentReportModel, FindingModel
from backend.app.db.session import get_db_session, init_db
from backend.app.main import app
from backend.app.schemas.action import compute_canonical_parameters_hash
from backend.app.services.audit.hash_chain import AuditHashChainService
from backend.app.services.memory import FakeHindsightClient, HindsightMemoryService, seed_sample_memories
from supervisor.app.controls.emergency_stop import emergency_stop_controller
from supervisor.app.service import SupervisorService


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
def reset_state():
    """Ensure clean emergency stop and dependency overrides before/after each test."""
    emergency_stop_controller.reset_stops()
    yield
    emergency_stop_controller.reset_stops()
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_auth_token_endpoint_issues_valid_role_scoped_jwts():
    """1. Verify POST /api/v1/auth/token issues working JWTs for all 4 human roles."""
    roles = ["viewer", "engineer", "security_approver", "admin"]
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://test") as client:
        for role in roles:
            res = await client.post(
                "/api/v1/auth/token",
                json={"username": f"alice_{role}", "role": role},
            )
            assert res.status_code == 200
            data = res.json()
            assert data["token_type"] == "bearer"
            assert data["username"] == f"alice_{role}"
            assert data["role"] == role
            assert len(data["access_token"]) > 20

            decoded = decode_access_token(data["access_token"])
            assert decoded.username == f"alice_{role}"
            assert decoded.role.value == role


@pytest.mark.asyncio
async def test_analytics_summary_aggregates_incidents_actions_rollbacks_and_mttr(
    db_session: AsyncSession,
):
    """2. Verify GET /api/v1/analytics/summary aggregates incidents, rollbacks, MTTR, specialist metrics, and audit status."""
    now = datetime.now(timezone.utc)

    # 1. Resolved KNOWN incident (120s resolution time)
    inc1 = IncidentModel(
        id="INC-2026-0601",
        created_at=now - timedelta(seconds=120),
        updated_at=now,
        source="ALERT",
        title="Postgres pool exhausted",
        description="503s on checkout-api",
        cloud_provider="k8s-sim",
        service="checkout-api",
        environment="staging",
        categories=["database", "config"],
        severity="SEV2",
        state="RESOLVED",
        knowledge_class="KNOWN",
        symptoms=["HTTP 503"],
        verification_status="PASSED",
    )
    # 2. Active UNKNOWN SEV1 incident
    inc2 = IncidentModel(
        id="INC-2026-0602",
        created_at=now - timedelta(seconds=60),
        updated_at=now,
        source="ENGINEER",
        title="BGP tunnel failure",
        description="Calico CNI drop",
        cloud_provider="k8s-sim",
        service="kube-system",
        environment="prod",
        categories=["network"],
        severity="SEV1",
        state="AWAITING_APPROVAL",
        knowledge_class="UNKNOWN",
        symptoms=["BGP reset"],
        verification_status="NOT_RUN",
    )
    db_session.add_all([inc1, inc2])

    # Add specialist reports and findings
    rep_a03 = AgentReportModel(
        incident_id="INC-2026-0601",
        agent_id="A03",
        status="COMPLETE",
        hypotheses=[],
        could_not_verify=[],
        memory_candidates=[],
    )
    rep_a05 = AgentReportModel(
        incident_id="INC-2026-0601",
        agent_id="A05",
        status="COMPLETE",
        hypotheses=[],
        could_not_verify=[],
        memory_candidates=[],
    )
    db_session.add_all([rep_a03, rep_a05])

    fnd1 = FindingModel(
        id="FND-0601-1",
        incident_id="INC-2026-0601",
        agent_id="A03",
        kind="CONFIRMED_FACT",
        statement="Pool at 100/100",
        evidence=[],
        confidence=0.92,
    )
    fnd2 = FindingModel(
        id="FND-0601-2",
        incident_id="INC-2026-0601",
        agent_id="A05",
        kind="CONFIRMED_FACT",
        statement="Deploy 7f3a lowered DB_POOL_MAX",
        evidence=[],
        confidence=0.96,
    )
    db_session.add_all([fnd1, fnd2])

    # Add actions: 1 rolled back via Supervisor regression, 1 awaiting approval
    params_rollback = {"service": "checkout-api", "simulate_regression": True}
    act_rb = ActionModel(
        id="ACT-0601-RB",
        incident_id="INC-2026-0601",
        proposed_by="A05",
        tool="kubectl_rollout_undo",
        parameters=params_rollback,
        target_resources=["deployment/checkout-api"],
        rationale="Undo faulty config change",
        risk_level=2,
        idempotency_key="idemp-0601-rb",
        recovery_mechanism="STATE_EXPORT",
        status="PROPOSED",
        parameters_hash=compute_canonical_parameters_hash(params_rollback),
    )
    params_wait = {"target": "kube-system"}
    act_wait = ActionModel(
        id="ACT-0602-WAIT",
        incident_id="INC-2026-0602",
        proposed_by="A02",
        tool="revert_route_table",
        parameters=params_wait,
        target_resources=["vpc/rt-01"],
        rationale="Restore BGP route",
        risk_level=2,
        idempotency_key="idemp-0602-wait",
        recovery_mechanism="STATE_EXPORT",
        status="AWAITING_APPROVAL",
        parameters_hash=compute_canonical_parameters_hash(params_wait),
    )
    db_session.add_all([act_rb, act_wait])
    await db_session.flush()

    # Run Supervisor approval + automatic rollback on act_rb
    supervisor = SupervisorService()
    prop_res = await supervisor.evaluate_and_register_proposal(db_session, act_rb, environment="staging")
    await supervisor.handle_approval_decision(
        session=db_session,
        approval_id=prop_res["approval_id"],
        decision="APPROVED",
        approver_user="sre_lead",
        user_role="engineer",
        parameters_hash=act_rb.parameters_hash,
        comment="Execute with snapshot safety",
    )
    await db_session.commit()

    async def override_get_db_session():
        yield db_session

    app.dependency_overrides[get_db_session] = override_get_db_session

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        tok_res = await client.post("/api/v1/auth/token", json={"username": "obs", "role": "viewer"})
        token = tok_res.json()["access_token"]

        res = await client.get(
            "/api/v1/analytics/summary",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert res.status_code == 200
        summary = res.json()

        assert summary["total_incidents"] == 2
        assert summary["by_severity"]["SEV1"] == 1
        assert summary["by_severity"]["SEV2"] == 1
        assert summary["by_knowledge_class"]["KNOWN"] == 1
        assert summary["by_knowledge_class"]["UNKNOWN"] == 1
        assert summary["total_actions_proposed"] == 2
        assert summary["actions_rolled_back"] == 1
        assert summary["actions_awaiting_approval"] == 1
        assert summary["total_recovery_points_captured"] >= 1
        assert summary["audit_chain_valid"] is True
        assert summary["audit_records_count"] >= 3

        agents = {item["agent_id"]: item for item in summary["specialist_activity"]}
        assert "A03" in agents and agents["A03"]["avg_confidence"] == 0.92
        assert "A05" in agents and agents["A05"]["avg_confidence"] == 0.96


@pytest.mark.asyncio
async def test_actions_list_endpoint_returns_actions_and_snapshots_for_incident(db_session: AsyncSession):
    """3. Verify GET /api/v1/actions?incident_id=... returns actions enriched with RecoveryPointModel snapshots."""
    incident = IncidentModel(
        id="INC-2026-0603",
        source="ALERT",
        title="Checkout API outage",
        description="503 storm",
        cloud_provider="k8s-sim",
        service="checkout-api",
        environment="staging",
        severity="SEV2",
        state="PROPOSED",
        symptoms=["503"],
    )
    db_session.add(incident)

    params = {"deployment": "checkout-api", "revision": "41"}
    action = ActionModel(
        id="ACT-0603-UNDO",
        incident_id="INC-2026-0603",
        proposed_by="A04",
        tool="kubectl_rollout_undo",
        parameters=params,
        target_resources=["deployment/checkout-api"],
        rationale="Roll back bad deployment",
        risk_level=2,
        idempotency_key="idemp-0603-undo",
        recovery_mechanism="STATE_EXPORT",
        status="SUCCEEDED",
        parameters_hash=compute_canonical_parameters_hash(params),
    )
    db_session.add(action)

    snp = RecoveryPointModel(
        id="SNP-0603-01",
        action_id="ACT-0603-UNDO",
        resource_id="deployment/checkout-api",
        recovery_type="STATE_EXPORT",
        storage_location="local://snapshots/snp-0603-01.json",
        checksum="abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123456789",
        verified_restorable=True,
    )
    db_session.add(snp)
    await db_session.commit()

    async def override_get_db_session():
        yield db_session

    app.dependency_overrides[get_db_session] = override_get_db_session

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        tok_res = await client.post("/api/v1/auth/token", json={"username": "viewer1", "role": "viewer"})
        token = tok_res.json()["access_token"]

        res = await client.get(
            "/api/v1/actions?incident_id=INC-2026-0603",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert res.status_code == 200
        actions = res.json()
        assert len(actions) == 1
        assert actions[0]["id"] == "ACT-0603-UNDO"
        assert len(actions[0]["recovery_points"]) == 1
        assert actions[0]["recovery_points"][0]["id"] == "SNP-0603-01"
        assert actions[0]["recovery_points"][0]["verified_restorable"] is True


def test_websocket_incident_stream_connect_and_broadcast():
    """4. Verify WS /ws/incidents/{id} sends CONNECTED payload and delivers broadcast events."""
    with TestClient(app) as client:
        with client.websocket_connect("/ws/incidents/INC-2026-WS01") as ws:
            initial = ws.receive_json()
            assert initial["event"] == "CONNECTED"
            assert initial["incident_id"] == "INC-2026-WS01"
            assert initial["status"] == "streaming"

            # Broadcast event on the TestClient event loop
            assert client.portal is not None
            client.portal.call(
                incident_ws_manager.broadcast_incident_event,
                "INC-2026-WS01",
                "SPECIALIST_COMPLETED",
                {"agent_id": "A03", "confidence": 0.95},
            )

            pushed = ws.receive_json()
            assert pushed["event"] == "SPECIALIST_COMPLETED"
            assert pushed["incident_id"] == "INC-2026-WS01"
            assert pushed["payload"]["agent_id"] == "A03"
            assert pushed["payload"]["confidence"] == 0.95


def test_frontend_components_and_pages_exist_and_complete():
    """5. Verify all 11 React TypeScript frontend files exist, are non-empty, and reference required API paths."""
    root = Path(__file__).resolve().parents[2] / "frontend" / "src"
    expected_files = [
        root / "api" / "client.ts",
        root / "components" / "IncidentTimeline.tsx",
        root / "components" / "ApprovalModal.tsx",
        root / "components" / "MemoryProvenance.tsx",
        root / "components" / "EmergencyStop.tsx",
        root / "components" / "PostMortemViewer.tsx",
        root / "pages" / "IncidentsPage.tsx",
        root / "pages" / "IncidentDetailPage.tsx",
        root / "pages" / "ApprovalsPage.tsx",
        root / "pages" / "AnalyticsPage.tsx",
        root / "App.tsx",
    ]

    for file_path in expected_files:
        assert file_path.exists(), f"Missing frontend file: {file_path}"
        content = file_path.read_text(encoding="utf-8")
        assert len(content) > 200, f"Frontend file appears incomplete: {file_path}"

    client_ts = (root / "api" / "client.ts").read_text(encoding="utf-8")
    for required_endpoint in [
        "/auth/token",
        "/analytics/summary",
        "/incidents",
        "/confirm-resolution",
        "/actions",
        "/approvals",
        "/ws/incidents/",
    ]:
        assert required_endpoint in client_ts


@pytest.mark.asyncio
async def test_dashboard_workflow_incident_to_approval_and_snapshot_visibility(db_session: AsyncSession):
    """6. Simulate full UI workflow: /auth/token -> submit incident -> /reports /memory /actions /approvals -> approve."""
    from backend.app.api.v1.endpoints import incidents as incidents_ep

    fake_client = FakeHindsightClient(base_url="http://localhost:8888")
    mem_service = HindsightMemoryService(client=fake_client)
    await seed_sample_memories(mem_service)
    incidents_ep._memory_service = mem_service

    async def override_get_db_session():
        yield db_session

    app.dependency_overrides[get_db_session] = override_get_db_session

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Obtain engineer token
        tok_res = await client.post("/api/v1/auth/token", json={"username": "ui_eng", "role": "engineer"})
        eng_token = tok_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {eng_token}"}

        # 2. Submit Scenario 1 incident via UI API
        create_res = await client.post(
            "/api/v1/incidents",
            headers=headers,
            json={
                "title": "PostgreSQL Connection Pool Exhaustion on checkout-api",
                "description": "HTTP 503 on /checkout; DB_POOL_MAX lowered in deploy 7f3a; pool 100/100.",
                "cloud_provider": "k8s-sim",
                "service": "checkout-api",
                "environment": "staging",
                "severity_hint": "SEV2",
                "categories": ["database", "config"],
            },
        )
        assert create_res.status_code == 202
        incident = create_res.json()
        inc_id = incident["id"]

        # 3. Fetch reports, memory, actions, approvals
        rep_res = await client.get(f"/api/v1/incidents/{inc_id}/reports", headers=headers)
        assert rep_res.status_code == 200
        assert len(rep_res.json()) >= 1

        mem_res = await client.get(f"/api/v1/incidents/{inc_id}/memory", headers=headers)
        assert mem_res.status_code == 200
        assert mem_res.json()["verified_count"] >= 1

        act_res = await client.get(f"/api/v1/incidents/{inc_id}/actions", headers=headers)
        assert act_res.status_code == 200
        actions = act_res.json()
        assert len(actions) >= 1

        # 4. If an L2/L3 approval is pending, approve it and check snapshot creation
        appr_res = await client.get("/api/v1/approvals?status=pending", headers=headers)
        assert appr_res.status_code == 200
        pending = appr_res.json()
        if pending:
            ap = pending[0]
            matching_action = next(a for a in actions if a["id"] == ap["action_id"])
            # Use security_approver token so both L2 and L3 succeed cleanly
            sec_tok = (
                await client.post("/api/v1/auth/token", json={"username": "sec_lead", "role": "security_approver"})
            ).json()["access_token"]
            dec_res = await client.post(
                f"/api/v1/approvals/{ap['id']}/decision",
                headers={"Authorization": f"Bearer {sec_tok}"},
                json={
                    "decision": "APPROVED",
                    "comment": "UI approval check",
                    "parameters_hash": ap["parameters_hash"],
                    "confirm_resource_name": matching_action["target_resources"][0],
                },
            )
            assert dec_res.status_code == 200

            # Verify recovery snapshot now visible in /actions
            updated_acts = (await client.get(f"/api/v1/actions?incident_id={inc_id}", headers=headers)).json()
            assert any(len(a["recovery_points"]) >= 1 for a in updated_acts)


@pytest.mark.asyncio
async def test_dashboard_workflow_confirm_resolution_updates_analytics_verified_memories(
    db_session: AsyncSession,
):
    """7. Confirm resolution via UI endpoint and verify analytics summary increments verified_memories_retained."""
    from backend.app.api.v1.endpoints import incidents as incidents_ep

    fake_client = FakeHindsightClient(base_url="http://localhost:8888")
    mem_service = HindsightMemoryService(client=fake_client)
    incidents_ep._memory_service = mem_service

    inc = IncidentModel(
        id="INC-2026-0607",
        source="ENGINEER",
        title="Redis cache latency spike on cart-service",
        description="High eviction rate",
        cloud_provider="k8s-sim",
        service="cart-service",
        environment="staging",
        categories=["database", "traffic"],
        severity="SEV3",
        state="RESOLVED",
        symptoms=["Eviction spike"],
        root_cause_status="SUSPECTED",
        root_cause_summary="TTL policy misconfigured",
        resolution_summary="Restored TTL policy",
        verification_status="PASSED",
    )
    db_session.add(inc)
    await db_session.commit()

    async def override_get_db_session():
        yield db_session

    app.dependency_overrides[get_db_session] = override_get_db_session

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        tok = (await client.post("/api/v1/auth/token", json={"username": "sre_eng", "role": "engineer"})).json()[
            "access_token"
        ]
        headers = {"Authorization": f"Bearer {tok}"}

        before = (await client.get("/api/v1/analytics/summary", headers=headers)).json()
        assert before["verified_memories_retained"] == 0

        conf_res = await client.post(
            "/api/v1/incidents/INC-2026-0607/confirm-resolution",
            headers=headers,
            json={"notes": "Confirmed stable for 15 minutes", "root_cause_status": "CONFIRMED"},
        )
        assert conf_res.status_code == 200
        assert conf_res.json()["state"] == "CLOSED"

        after = (await client.get("/api/v1/analytics/summary", headers=headers)).json()
        assert after["verified_memories_retained"] == 1
        assert after["resolved_or_closed_incidents"] == 1


@pytest.mark.asyncio
async def test_analytics_endpoint_enforces_rbac_authentication():
    """8. Verify unauthenticated calls to GET /api/v1/analytics/summary return 401 Unauthorized."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get("/api/v1/analytics/summary")
        assert res.status_code == 401
