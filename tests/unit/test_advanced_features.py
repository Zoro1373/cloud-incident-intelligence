"""Unit and Integration Tests for Phase 7:
Advanced SRE & Chaos Engineering Features (Spec Tasks T-016 & T-029).

Tests:
1. test_predictive_failure_detector_flags_imminent_db_pool_saturation
2. test_predictive_failure_detector_normal_stable_metrics
3. test_failure_simulator_injects_scenario_and_triggers_orchestrator
4. test_failure_simulator_blocked_in_production_environment
5. test_incident_replay_tracks_audit_timeline_and_memory_evolution
6. test_agent_behavior_monitor_detects_healthy_and_drifting_agents
7. test_sla_downtime_estimator_computes_budget_burn_and_known_mttr_reduction
8. test_advanced_endpoints_404_and_auth_enforcement
"""

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from backend.app.core.config import settings
from backend.app.core.security import UserRole, create_access_token
from backend.app.db.models.incident import IncidentModel
from backend.app.db.models.report import AgentReportModel, FindingModel
from backend.app.db.session import get_db_session, init_db
from backend.app.main import app
from backend.app.services.audit.hash_chain import AuditHashChainService
from backend.app.services.memory import FakeHindsightClient, HindsightMemoryService, seed_sample_memories
from supervisor.app.controls.emergency_stop import emergency_stop_controller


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
def cleanup():
    """Reset dependency overrides, emergency stop state, and ENVIRONMENT after each test."""
    orig_env = settings.ENVIRONMENT
    emergency_stop_controller.reset_stops()
    yield
    settings.ENVIRONMENT = orig_env
    emergency_stop_controller.reset_stops()
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_predictive_failure_detector_flags_imminent_db_pool_saturation():
    """1. Verify rising DB pool metrics (65% -> 78% -> 91%) trigger IMMINENT_FAILURE and Hindsight matches."""
    from backend.app.api.v1.endpoints import incidents as incidents_ep

    fake_client = FakeHindsightClient(base_url="http://localhost:8888")
    mem_service = HindsightMemoryService(client=fake_client)
    await seed_sample_memories(mem_service)
    incidents_ep._memory_service = mem_service

    token = create_access_token("sre_eng", UserRole.ENGINEER)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post(
            "/api/v1/advanced/predict",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "service": "checkout-api",
                "metric_name": "db_connection_pool_pct",
                "threshold": 100.0,
                "environment": "staging",
                "samples": [
                    {"timestamp_minutes_ago": 10.0, "value": 65.0},
                    {"timestamp_minutes_ago": 5.0, "value": 78.0},
                    {"timestamp_minutes_ago": 0.0, "value": 91.0},
                ],
            },
        )
        assert res.status_code == 200
        data = res.json()
        assert data["risk_level"] == "IMMINENT_FAILURE"
        assert data["slope_per_minute"] > 2.0
        assert data["minutes_to_threshold"] is not None
        assert data["minutes_to_threshold"] < 30.0
        assert data["predicted_category"] == "database"
        assert len(data["hindsight_preventive_matches"]) >= 1


@pytest.mark.asyncio
async def test_predictive_failure_detector_normal_stable_metrics():
    """2. Verify flat stable metrics (30% -> 31% -> 30%) classify as NORMAL."""
    token = create_access_token("sre_eng", UserRole.ENGINEER)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post(
            "/api/v1/advanced/predict",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "service": "cart-service",
                "metric_name": "cpu_utilization_pct",
                "threshold": 90.0,
                "environment": "staging",
                "samples": [
                    {"timestamp_minutes_ago": 10.0, "value": 30.0},
                    {"timestamp_minutes_ago": 5.0, "value": 31.0},
                    {"timestamp_minutes_ago": 0.0, "value": 30.0},
                ],
            },
        )
        assert res.status_code == 200
        data = res.json()
        assert data["risk_level"] == "NORMAL"
        assert data["slope_per_minute"] == 0.0
        assert data["minutes_to_threshold"] is None


@pytest.mark.asyncio
async def test_failure_simulator_injects_scenario_and_triggers_orchestrator(db_session: AsyncSession):
    """3. Verify POST /api/v1/advanced/simulate injects cascading_retry_storm and executes ORCH + specialists."""
    from backend.app.api.v1.endpoints import incidents as incidents_ep

    fake_client = FakeHindsightClient(base_url="http://localhost:8888")
    mem_service = HindsightMemoryService(client=fake_client)
    await seed_sample_memories(mem_service)
    incidents_ep._memory_service = mem_service

    async def override_get_db_session():
        yield db_session

    app.dependency_overrides[get_db_session] = override_get_db_session

    token = create_access_token("chaos_eng", UserRole.ENGINEER)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post(
            "/api/v1/advanced/simulate",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "scenario_key": "cascading_retry_storm",
                "environment": "dev",
                "trigger_incident": True,
            },
        )
        assert res.status_code == 200
        data = res.json()
        assert data["simulation_id"].startswith("SIM-")
        assert data["scenario_key"] == "cascading_retry_storm"
        assert data["created_incident_id"] is not None
        assert len(data["assigned_agents"]) >= 2

        # Verify audit log recorded FAILURE_SIMULATION_INJECTED
        admin_tok = create_access_token("auditor", UserRole.ADMIN)
        audit_res = await client.get(
            f"/api/v1/audit?incident_id={data['created_incident_id']}",
            headers={"Authorization": f"Bearer {admin_tok}"},
        )
        assert audit_res.status_code == 200
        events = [r["event_type"] for r in audit_res.json()]
        assert "FAILURE_SIMULATION_INJECTED" in events


@pytest.mark.asyncio
async def test_failure_simulator_blocked_in_production_environment(db_session: AsyncSession):
    """4. Verify POST /api/v1/advanced/simulate strictly blocks execution with 403 when ENVIRONMENT=prod."""
    async def override_get_db_session():
        yield db_session

    app.dependency_overrides[get_db_session] = override_get_db_session
    settings.ENVIRONMENT = "prod"

    token = create_access_token("chaos_eng", UserRole.ENGINEER)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post(
            "/api/v1/advanced/simulate",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "scenario_key": "db_pool_exhaustion",
                "environment": "dev",
                "trigger_incident": True,
            },
        )
        assert res.status_code == 403
        assert "forbidden" in res.json()["detail"].lower()


@pytest.mark.asyncio
async def test_incident_replay_tracks_audit_timeline_and_memory_evolution(db_session: AsyncSession):
    """5. Verify replay compares original UNKNOWN class vs replayed KNOWN class after confirmed resolution."""
    from backend.app.api.v1.endpoints import incidents as incidents_ep

    fake_client = FakeHindsightClient(base_url="http://localhost:8888")
    mem_service = HindsightMemoryService(client=fake_client)
    incidents_ep._memory_service = mem_service

    inc = IncidentModel(
        id="INC-2026-0705",
        source="ALERT",
        title="Novel gRPC stream GOAWAY reset on payment-orchestrator",
        description="HTTP/2 frame header overflow in payment-orchestrator",
        cloud_provider="k8s-sim",
        service="payment-orchestrator",
        environment="staging",
        categories=["network"],
        severity="SEV2",
        state="RESOLVED",
        knowledge_class="UNKNOWN",
        symptoms=["gRPC GOAWAY ENHANCE_YOUR_CALM", "HTTP/2 frame overflow"],
        root_cause_status="SUSPECTED",
        root_cause_summary="Ingress maxConcurrentStreams misconfigured",
        resolution_summary="Increased maxConcurrentStreams to 256 and verified healthy stream rate",
        verification_status="PASSED",
    )
    db_session.add(inc)
    await db_session.flush()

    await AuditHashChainService.append_record(
        session=db_session,
        actor="system",
        event_type="INCIDENT_CREATED",
        incident_id="INC-2026-0705",
        payload={"knowledge_class": "UNKNOWN"},
    )
    await db_session.commit()

    async def override_get_db_session():
        yield db_session

    app.dependency_overrides[get_db_session] = override_get_db_session

    token = create_access_token("sre_eng", UserRole.ENGINEER)
    headers = {"Authorization": f"Bearer {token}"}
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Confirm resolution so it promotes into iir-verified bank
        conf = await client.post(
            "/api/v1/incidents/INC-2026-0705/confirm-resolution",
            headers=headers,
            json={"notes": "Confirmed HTTP/2 stream fix", "root_cause_status": "CONFIRMED"},
        )
        assert conf.status_code == 200

        # Replay the incident against evolved Hindsight memory
        replay_res = await client.post("/api/v1/advanced/replay/INC-2026-0705", headers=headers)
        assert replay_res.status_code == 200
        replay = replay_res.json()

        assert replay["incident_id"] == "INC-2026-0705"
        assert replay["original_knowledge_class"] == "UNKNOWN"
        assert replay["replayed_knowledge_class"] == "KNOWN"
        assert replay["total_audit_steps"] >= 2
        assert "evolved" in replay["memory_evolution_note"].lower()


@pytest.mark.asyncio
async def test_agent_behavior_monitor_detects_healthy_and_drifting_agents(db_session: AsyncSession):
    """6. Verify GET /api/v1/advanced/agent-behavior marks healthy A03 and flags drifting A07."""
    inc = IncidentModel(
        id="INC-2026-0706",
        source="ALERT",
        title="Telemetry test incident",
        description="Behavioral evaluation seed",
        cloud_provider="k8s-sim",
        service="postgres-db",
        environment="staging",
        severity="SEV3",
        state="INVESTIGATING",
        symptoms=["Slow query"],
    )
    db_session.add(inc)

    # Healthy A03 (3 COMPLETE reports, high confidence)
    for idx in range(3):
        db_session.add(
            AgentReportModel(
                incident_id="INC-2026-0706",
                agent_id="A03",
                status="COMPLETE",
                hypotheses=[],
                could_not_verify=[],
                memory_candidates=[],
            )
        )
        db_session.add(
            FindingModel(
                id=f"FND-0706-A03-{idx}",
                incident_id="INC-2026-0706",
                agent_id="A03",
                kind="CONFIRMED_FACT",
                statement="Healthy DB telemetry",
                evidence=[],
                confidence=0.94,
            )
        )

    # Drifting A07 (2 FAILED out of 3, low confidence)
    for idx, st in enumerate(["FAILED", "FAILED", "COMPLETE"]):
        db_session.add(
            AgentReportModel(
                incident_id="INC-2026-0706",
                agent_id="A07",
                status=st,
                hypotheses=[],
                could_not_verify=[],
                memory_candidates=[],
            )
        )
    db_session.add(
        FindingModel(
            id="FND-0706-A07-0",
            incident_id="INC-2026-0706",
            agent_id="A07",
            kind="AI_HYPOTHESIS",
            statement="Uncertain disk telemetry",
            evidence=[],
            confidence=0.32,
        )
    )
    await db_session.commit()

    async def override_get_db_session():
        yield db_session

    app.dependency_overrides[get_db_session] = override_get_db_session

    token = create_access_token("obs", UserRole.VIEWER)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get(
            "/api/v1/advanced/agent-behavior",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert res.status_code == 200
        report = res.json()
        assert report["overall_fleet_health"] == "DEGRADED"
        by_id = {a["agent_id"]: a for a in report["agents"]}
        assert by_id["A03"]["drift_status"] == "HEALTHY"
        assert by_id["A07"]["drift_status"] == "DRIFT_DETECTED"
        assert by_id["A07"]["failure_rate"] >= 0.6


@pytest.mark.asyncio
async def test_sla_downtime_estimator_computes_budget_burn_and_known_mttr_reduction(db_session: AsyncSession):
    """7. Verify KNOWN SEV1 incidents consume significantly less SLO budget than UNKNOWN SEV1 incidents."""
    inc_unknown = IncidentModel(
        id="INC-2026-0707-U",
        source="ALERT",
        title="Novel outage",
        description="Unknown root cause",
        cloud_provider="k8s-sim",
        service="checkout-api",
        environment="prod",
        severity="SEV1",
        state="INVESTIGATING",
        knowledge_class="UNKNOWN",
        symptoms=["503"],
    )
    inc_known = IncidentModel(
        id="INC-2026-0707-K",
        source="ALERT",
        title="Known DB outage",
        description="Known root cause",
        cloud_provider="k8s-sim",
        service="checkout-api",
        environment="prod",
        severity="SEV1",
        state="INVESTIGATING",
        knowledge_class="KNOWN",
        symptoms=["503"],
    )
    db_session.add_all([inc_unknown, inc_known])
    await db_session.commit()

    async def override_get_db_session():
        yield db_session

    app.dependency_overrides[get_db_session] = override_get_db_session

    token = create_access_token("obs", UserRole.VIEWER)
    headers = {"Authorization": f"Bearer {token}"}
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res_u = await client.get("/api/v1/advanced/sla-risk/INC-2026-0707-U?slo_target_pct=99.9", headers=headers)
        res_k = await client.get("/api/v1/advanced/sla-risk/INC-2026-0707-K?slo_target_pct=99.9", headers=headers)
        assert res_u.status_code == 200
        assert res_k.status_code == 200

        data_u = res_u.json()
        data_k = res_k.json()

        assert data_u["monthly_error_budget_minutes"] == 43.2
        assert data_k["estimated_downtime_minutes"] < data_u["estimated_downtime_minutes"]
        assert data_k["error_budget_consumed_pct"] < data_u["error_budget_consumed_pct"]


@pytest.mark.asyncio
async def test_advanced_endpoints_404_and_auth_enforcement(db_session: AsyncSession):
    """8. Verify 401 unauthenticated across advanced routes and 404 for unknown incidents on /replay and /sla-risk."""
    async def override_get_db_session():
        yield db_session

    app.dependency_overrides[get_db_session] = override_get_db_session

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Unauthenticated -> 401
        assert (await client.post("/api/v1/advanced/replay/INC-MISSING")).status_code == 401
        assert (await client.get("/api/v1/advanced/sla-risk/INC-MISSING")).status_code == 401
        assert (await client.get("/api/v1/advanced/agent-behavior")).status_code == 401

        # 2. Authenticated with nonexistent incident -> 404
        token = create_access_token("obs", UserRole.VIEWER)
        headers = {"Authorization": f"Bearer {token}"}
        res_rep = await client.post("/api/v1/advanced/replay/INC-MISSING", headers=headers)
        res_sla = await client.get("/api/v1/advanced/sla-risk/INC-MISSING", headers=headers)
        assert res_rep.status_code == 404
        assert res_sla.status_code == 404
