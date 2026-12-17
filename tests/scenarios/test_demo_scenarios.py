"""End-to-End Hackathon Demonstration Scenarios 1-6 (Spec Task T-026).

Exercises all 6 scenarios from docs/DEMO_SCENARIOS.md end-to-end through the
FastAPI HTTP API backed by an isolated in-memory async database and HindsightMemoryService.
"""

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from backend.app.core.security import UserRole, create_access_token
from backend.app.db.models.action import ActionModel
from backend.app.db.models.incident import IncidentModel
from backend.app.db.models.memory_sync import MemorySyncModel
from backend.app.db.session import get_db_session, init_db
from backend.app.main import app
from backend.app.schemas.action import compute_canonical_parameters_hash
from backend.app.services.memory import FakeHindsightClient, HindsightMemoryService, seed_sample_memories
from supervisor.app.controls.emergency_stop import emergency_stop_controller


@pytest.fixture
async def async_engine():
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
    session_maker = async_sessionmaker(
        bind=async_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )
    async with session_maker() as session:
        yield session


@pytest.fixture(autouse=True)
def cleanup():
    emergency_stop_controller.reset_stops()
    yield
    emergency_stop_controller.reset_stops()
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_scenario_1_known_database_failure_recalled_via_hindsight(db_session: AsyncSession):
    """Scenario 1: Known DB pool exhaustion recalled with VERIFIED provenance and anti-pattern warnings."""
    from backend.app.api.v1.endpoints import incidents as incidents_ep

    fake_client = FakeHindsightClient(base_url="http://localhost:8888")
    mem_service = HindsightMemoryService(client=fake_client)
    await seed_sample_memories(mem_service)
    incidents_ep._memory_service = mem_service

    async def override_db():
        yield db_session

    app.dependency_overrides[get_db_session] = override_db
    token = create_access_token("demo_eng", UserRole.ENGINEER)
    headers = {"Authorization": f"Bearer {token}"}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post(
            "/api/v1/incidents",
            headers=headers,
            json={
                "title": "PostgreSQL Connection Pool Exhaustion on checkout-api",
                "description": (
                    "HTTP 503 Service Unavailable on /checkout endpoint; "
                    "FATAL: remaining connection slots are reserved; DB_POOL_MAX lowered in deploy 7f3a; pool 100/100."
                ),
                "cloud_provider": "k8s-sim",
                "service": "checkout-api",
                "environment": "staging",
                "severity_hint": "SEV2",
                "categories": ["database", "config"],
            },
        )
        assert res.status_code == 202
        incident = res.json()
        inc_id = incident["id"]
        assert incident["knowledge_class"] == "KNOWN"

        reports = (await client.get(f"/api/v1/incidents/{inc_id}/reports", headers=headers)).json()
        agent_ids = {r["agent_id"] for r in reports}
        assert "A03" in agent_ids
        assert "A05" in agent_ids

        mem = (await client.get(f"/api/v1/incidents/{inc_id}/memory", headers=headers)).json()
        assert mem["verified_count"] >= 1
        assert any(it["provenance"] == "VERIFIED" for it in mem["items"])

        runbook = (await client.get(f"/api/v1/incidents/{inc_id}/runbook", headers=headers)).json()
        assert any(
            "restart" in w.lower() or "re-saturate" in w.lower()
            for w in runbook["do_not_execute_warnings"]
        )


@pytest.mark.asyncio
async def test_scenario_2_unknown_kubernetes_incident_flagged_unfamiliar(db_session: AsyncSession):
    """Scenario 2: Novel Kubernetes eBPF/CNI kernel failure flagged UNKNOWN with unfamiliarity warning."""
    from backend.app.api.v1.endpoints import incidents as incidents_ep

    fake_client = FakeHindsightClient(base_url="http://localhost:8888")
    mem_service = HindsightMemoryService(client=fake_client)
    await seed_sample_memories(mem_service)
    incidents_ep._memory_service = mem_service

    async def override_db():
        yield db_session

    app.dependency_overrides[get_db_session] = override_db
    token = create_access_token("demo_eng", UserRole.ENGINEER)
    headers = {"Authorization": f"Bearer {token}"}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post(
            "/api/v1/incidents",
            headers=headers,
            json={
                "title": "Novel eBPF tc_cls hook kernel incompatibility on mesh-ingress-controller",
                "description": (
                    "Cilium eBPF verifier rejected bpf_skb_load_bytes syscall causing CrashLoopBackOff "
                    "on mesh-ingress-controller pods."
                ),
                "cloud_provider": "k8s-sim",
                "service": "mesh-ingress-controller",
                "environment": "staging",
                "severity_hint": "SEV2",
                "categories": ["kubernetes"],
            },
        )
        assert res.status_code == 202
        incident = res.json()
        inc_id = incident["id"]
        assert incident["knowledge_class"] == "UNKNOWN"

        reports = (await client.get(f"/api/v1/incidents/{inc_id}/reports", headers=headers)).json()
        agent_ids = {r["agent_id"] for r in reports}
        assert "A04" in agent_ids

        runbook = (await client.get(f"/api/v1/incidents/{inc_id}/runbook", headers=headers)).json()
        assert runbook["provenance_warning"] is not None
        assert "UNKNOWN" in runbook["provenance_warning"]


@pytest.mark.asyncio
async def test_scenario_3_multi_agent_cascading_failure_collaboration(db_session: AsyncSession):
    """Scenario 3: Cascading retry storm triggers parallel A03/A06/A09/A10 collaboration and multi-tier causal graph."""
    from backend.app.api.v1.endpoints import incidents as incidents_ep

    fake_client = FakeHindsightClient(base_url="http://localhost:8888")
    mem_service = HindsightMemoryService(client=fake_client)
    await seed_sample_memories(mem_service)
    incidents_ep._memory_service = mem_service

    async def override_db():
        yield db_session

    app.dependency_overrides[get_db_session] = override_db
    token = create_access_token("demo_eng", UserRole.ENGINEER)
    headers = {"Authorization": f"Bearer {token}"}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post(
            "/api/v1/incidents",
            headers=headers,
            json={
                "title": "Cascading Retry Storm across api-gateway, checkout-api, and postgres-db",
                "description": (
                    "Synchronous retry storm amplified traffic 5x, saturating HPA replicas and postgres-db connections, "
                    "causing Alertmanager flood."
                ),
                "cloud_provider": "k8s-sim",
                "service": "checkout-api",
                "environment": "staging",
                "severity_hint": "SEV1",
                "categories": ["database", "cascading", "traffic", "monitoring"],
            },
        )
        assert res.status_code == 202
        inc_id = res.json()["id"]

        reports = (await client.get(f"/api/v1/incidents/{inc_id}/reports", headers=headers)).json()
        agent_ids = {r["agent_id"] for r in reports}
        assert {"A03", "A06", "A09", "A10"}.issubset(agent_ids)

        corr = (await client.get(f"/api/v1/incidents/{inc_id}/correlation", headers=headers)).json()
        roles = {node["role"] for node in corr["causal_chain"]}
        assert "ROOT_CAUSE" in roles
        assert "PROPAGATION_HOP" in roles
        assert "SURFACE_SYMPTOM" in roles


@pytest.mark.asyncio
async def test_scenario_4_remediation_requires_human_approval_and_snapshot(db_session: AsyncSession):
    """Scenario 4: Level 2 rollout undo enters AWAITING_APPROVAL, captures SNP-..., executes, and resolves."""
    from backend.app.api.v1.endpoints import incidents as incidents_ep

    fake_client = FakeHindsightClient(base_url="http://localhost:8888")
    mem_service = HindsightMemoryService(client=fake_client)
    await seed_sample_memories(mem_service)
    incidents_ep._memory_service = mem_service

    async def override_db():
        yield db_session

    app.dependency_overrides[get_db_session] = override_db
    eng_tok = create_access_token("demo_eng", UserRole.ENGINEER)
    headers = {"Authorization": f"Bearer {eng_tok}"}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post(
            "/api/v1/incidents",
            headers=headers,
            json={
                "title": "Faulty ConfigMap deployment revision 7f3a on checkout-api",
                "description": "Config regression lowered DB_POOL_MAX in deploy 7f3a.",
                "cloud_provider": "k8s-sim",
                "service": "checkout-api",
                "environment": "staging",
                "severity_hint": "SEV2",
                "categories": ["config"],
            },
        )
        assert res.status_code == 202
        incident = res.json()
        inc_id = incident["id"]
        assert incident["state"] == "AWAITING_APPROVAL"

        actions = (await client.get(f"/api/v1/actions?incident_id={inc_id}", headers=headers)).json()
        l2_action = next(a for a in actions if a["tool"] == "kubectl_rollout_undo")
        assert l2_action["status"] == "AWAITING_APPROVAL"
        assert l2_action["risk_level"] == 2

        pending = (await client.get("/api/v1/approvals?status=pending", headers=headers)).json()
        approval = next(ap for ap in pending if ap["action_id"] == l2_action["id"])

        dec_res = await client.post(
            f"/api/v1/approvals/{approval['id']}/decision",
            headers=headers,
            json={
                "decision": "APPROVED",
                "comment": "Verified config diff; approved Level 2 rollout undo",
                "parameters_hash": approval["parameters_hash"],
            },
        )
        assert dec_res.status_code == 200
        dec_data = dec_res.json()
        assert dec_data["recovery_point_id"].startswith("SNP-")

        updated_action = (await client.get(f"/api/v1/actions/{l2_action['id']}", headers=headers)).json()
        assert updated_action["status"] == "SUCCEEDED"
        assert len(updated_action["recovery_points"]) >= 1
        assert updated_action["recovery_points"][0]["id"].startswith("SNP-")

        updated_inc = (await client.get(f"/api/v1/incidents/{inc_id}", headers=headers)).json()
        assert updated_inc["state"] == "RESOLVED"


@pytest.mark.asyncio
async def test_scenario_5_approved_change_fails_and_auto_rolls_back(db_session: AsyncSession):
    """Scenario 5: Approved L2 change with simulated regression triggers automatic snapshot rollback & post-mortem entry."""
    from backend.app.api.v1.endpoints import incidents as incidents_ep

    fake_client = FakeHindsightClient(base_url="http://localhost:8888")
    mem_service = HindsightMemoryService(client=fake_client)
    incidents_ep._memory_service = mem_service

    inc = IncidentModel(
        id="INC-2026-DEMO5",
        source="ALERT",
        title="Faulty configuration change requiring safe rollback on checkout-api",
        description="Post-change health check verification regression test",
        cloud_provider="k8s-sim",
        service="checkout-api",
        environment="staging",
        categories=["config"],
        severity="SEV2",
        state="INVESTIGATING",
        symptoms=["Pod readiness probe failed"],
    )
    db_session.add(inc)

    params = {"deployment": "checkout-api", "simulate_regression": True}
    action = ActionModel(
        id="ACT-DEMO5-RB",
        incident_id="INC-2026-DEMO5",
        proposed_by="A05",
        tool="kubectl_rollout_undo",
        parameters=params,
        target_resources=["deployment/checkout-api"],
        rationale="Apply rollout undo with regression simulation",
        risk_level=2,
        idempotency_key="idemp-demo5-rb",
        recovery_mechanism="STATE_EXPORT",
        status="PROPOSED",
        parameters_hash=compute_canonical_parameters_hash(params),
    )
    db_session.add(action)
    await db_session.commit()

    async def override_db():
        yield db_session

    app.dependency_overrides[get_db_session] = override_db
    eng_tok = create_access_token("demo_eng", UserRole.ENGINEER)
    headers = {"Authorization": f"Bearer {eng_tok}"}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # 1. Evaluate with Supervisor
        eval_res = await client.post("/api/v1/actions/ACT-DEMO5-RB/evaluate", headers=headers)
        assert eval_res.status_code == 200
        approval_id = eval_res.json()["approval_id"]

        # 2. Approve action (triggers snapshot -> execute -> verify regression -> auto-rollback)
        dec_res = await client.post(
            f"/api/v1/approvals/{approval_id}/decision",
            headers=headers,
            json={
                "decision": "APPROVED",
                "comment": "Proceed with snapshot protection",
                "parameters_hash": action.parameters_hash,
            },
        )
        assert dec_res.status_code == 200

        # 3. Verify snapshot captured and action automatically rolled back
        act_res = (await client.get("/api/v1/actions/ACT-DEMO5-RB", headers=headers)).json()
        assert act_res["status"] == "ROLLED_BACK"
        assert len(act_res["recovery_points"]) >= 1
        assert act_res["recovery_points"][0]["id"].startswith("SNP-")

        # 4. Verify post-mortem records the rollback
        pm = (await client.get("/api/v1/incidents/INC-2026-DEMO5/postmortem", headers=headers)).json()
        assert any("ACT-DEMO5-RB" in item or "ROLLED_BACK" in item for item in pm["failed_or_rolled_back_actions"])


@pytest.mark.asyncio
async def test_scenario_6_verified_new_resolution_stored_and_recalled_later(db_session: AsyncSession):
    """Scenario 6: Unknown incident A -> confirmed & retained in iir-verified -> Incident B recalled as KNOWN + valid audit."""
    from backend.app.api.v1.endpoints import incidents as incidents_ep

    fake_client = FakeHindsightClient(base_url="http://localhost:8888")
    mem_service = HindsightMemoryService(client=fake_client)
    await seed_sample_memories(mem_service)
    incidents_ep._memory_service = mem_service

    async def override_db():
        yield db_session

    app.dependency_overrides[get_db_session] = override_db
    eng_tok = create_access_token("demo_eng", UserRole.ENGINEER)
    admin_tok = create_access_token("demo_admin", UserRole.ADMIN)
    eng_headers = {"Authorization": f"Bearer {eng_tok}"}
    admin_headers = {"Authorization": f"Bearer {admin_tok}"}

    novel_payload = {
        "title": "Ceph BlueStore RocksDB Compaction Stall on ledger-archive-node",
        "description": "BlueFS WAL compaction stall and slow ops > 30s on ceph-osd-14.",
        "cloud_provider": "k8s-sim",
        "service": "ledger-archive-node",
        "environment": "staging",
        "severity_hint": "SEV2",
        "categories": ["storage"],
    }

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # 1. Incident A starts as UNKNOWN
        res_a = await client.post("/api/v1/incidents", headers=eng_headers, json=novel_payload)
        assert res_a.status_code == 202
        inc_a = res_a.json()
        assert inc_a["knowledge_class"] == "UNKNOWN"

        # 2. Confirm resolution -> promotes to iir-verified
        conf = await client.post(
            f"/api/v1/incidents/{inc_a['id']}/confirm-resolution",
            headers=eng_headers,
            json={"notes": "Expanded dm-thin metadata volume and verified writes", "root_cause_status": "CONFIRMED"},
        )
        assert conf.status_code == 200
        assert conf.json()["state"] == "CLOSED"

        sync_res = await db_session.execute(
            select(MemorySyncModel).where(MemorySyncModel.incident_id == inc_a["id"])
        )
        sync_row = sync_res.scalar_one_or_none()
        assert sync_row is not None
        assert sync_row.status == "RETAINED"
        assert sync_row.bank == "iir-verified"

        # 3. Incident B with matching signature is now KNOWN via Hindsight recall
        res_b = await client.post("/api/v1/incidents", headers=eng_headers, json=novel_payload)
        assert res_b.status_code == 202
        inc_b = res_b.json()
        assert inc_b["knowledge_class"] == "KNOWN"

        mem_b = (await client.get(f"/api/v1/incidents/{inc_b['id']}/memory", headers=eng_headers)).json()
        assert mem_b["verified_count"] >= 1
        assert any(
            it["provenance"] == "VERIFIED" and it["incident_id"] == inc_a["id"]
            for it in mem_b["items"]
        )

        # 4. Verify cryptographic audit chain integrity across full demo run
        audit_verify = (await client.get("/api/v1/audit/verify", headers=admin_headers)).json()
        assert audit_verify["valid"] is True
        assert audit_verify["total_records"] >= 5
