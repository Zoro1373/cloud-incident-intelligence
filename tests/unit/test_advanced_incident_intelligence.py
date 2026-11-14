"""Unit and Integration Tests for Phase 5:
Advanced Incident Intelligence (Spec Task T-023 & Phase 5 Intelligence Suite).

Tests:
1. test_root_cause_correlator_builds_multi_tier_causal_chain
2. test_known_related_unknown_detection_with_hindsight_reflect
3. test_cross_agent_knowledge_bus_publish_and_recall_with_provenance
4. test_intelligent_runbook_generator_includes_anti_patterns_and_5_phases
5. test_automated_postmortem_generator_after_resolution_and_rollback
6. test_change_impact_analyzer_computes_blast_radius_and_sla_risk
7. test_recovery_verification_summary_in_postmortem_and_correlation
8. test_intelligence_endpoints_404_and_rbac_protection
"""

from datetime import datetime, timezone
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from backend.app.core.security import UserRole, create_access_token
from backend.app.db.models.action import ActionModel
from backend.app.db.models.audit import AuditRecordModel
from backend.app.db.models.incident import IncidentModel
from backend.app.db.models.recovery import RecoveryPointModel
from backend.app.db.models.report import AgentReportModel, FindingModel
from backend.app.db.session import get_db_session, init_db
from backend.app.main import app
from backend.app.schemas.action import compute_canonical_parameters_hash
from backend.app.services.audit.hash_chain import AuditHashChainService
from backend.app.services.intelligence import (
    ChangeImpactAnalyzer,
    CrossAgentKnowledgeBus,
    IntelligentRunbookGenerator,
    PostMortemGenerator,
    RootCauseCorrelator,
    correlator,
    impact_analyzer,
    knowledge_bus,
    postmortem_generator,
    runbook_generator,
)
from backend.app.services.memory import (
    FakeHindsightClient,
    HindsightMemoryService,
    SAMPLE_INCIDENT_POSTGRES,
    seed_sample_memories,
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


@pytest.fixture
async def memory_service():
    """Provide a seeded FakeHindsightClient memory service."""
    fake_client = FakeHindsightClient(base_url="http://localhost:8888")
    mem_service = HindsightMemoryService(client=fake_client)
    await seed_sample_memories(mem_service)
    return mem_service


@pytest.mark.asyncio
async def test_root_cause_correlator_builds_multi_tier_causal_chain(
    db_session: AsyncSession, memory_service: HindsightMemoryService
):
    """1. Verify RootCauseCorrelator constructs hierarchical causal chain (Root Cause -> Propagation -> Symptom)."""
    incident = IncidentModel(
        id="INC-2026-0501",
        source="ALERT",
        title="PostgreSQL connection exhaustion on checkout-api",
        description="Checkout API failing with 503 errors and connection timeouts",
        cloud_provider="k8s-sim",
        service="checkout-api",
        environment="staging",
        severity="SEV2",
        state="INVESTIGATING",
        symptoms=[
            "HTTP 503 rate elevated > 10%",
            "FATAL: remaining connection slots are reserved",
            "Connection pool at 100/100",
        ],
        categories=["database", "config"],
        root_cause_status="SUSPECTED",
        root_cause_summary="DB_POOL_MAX was lowered from 100 to 20 in deploy 7f3a",
    )
    db_session.add(incident)

    # 1. Config Agent (A05) finding: ROOT_CAUSE
    f1 = FindingModel(
        id="FND-0501-A05",
        incident_id="INC-2026-0501",
        agent_id="A05",
        kind="CONFIRMED_FACT",
        statement="Deployment revision 7f3a modified configmap DB_POOL_MAX to 20",
        confidence=0.96,
        evidence=[{"id": "EV-01", "type": "config_diff"}],
    )
    # 2. Database Agent (A03) finding: ROOT_CAUSE
    f2 = FindingModel(
        id="FND-0501-A03",
        incident_id="INC-2026-0501",
        agent_id="A03",
        kind="CONFIRMED_FACT",
        statement="PostgreSQL max_connections reached 100% saturation",
        confidence=0.94,
        evidence=[{"id": "EV-02", "type": "db_metrics"}],
    )
    # 3. Cascading Failure Agent (A09) finding: PROPAGATION_HOP
    f3 = FindingModel(
        id="FND-0501-A09",
        incident_id="INC-2026-0501",
        agent_id="A09",
        kind="SUSPECTED_CAUSE",
        statement="Aggressive retry loop in cart-service amplified connection load by 400%",
        confidence=0.88,
        evidence=[{"id": "EV-03", "type": "trace_span"}],
    )
    # 4. Monitoring Agent (A10) finding: SURFACE_SYMPTOM
    f4 = FindingModel(
        id="FND-0501-A10",
        incident_id="INC-2026-0501",
        agent_id="A10",
        kind="SUSPECTED_CAUSE",
        statement="Prometheus alert firing: HighHttp5xxRate on checkout-api",
        confidence=0.99,
        evidence=[{"id": "EV-04", "type": "alert_event"}],
    )

    db_session.add_all([f1, f2, f3, f4])
    await db_session.flush()

    res = await correlator.correlate_incident(db_session, "INC-2026-0501", memory_service)

    assert res.incident_id == "INC-2026-0501"
    assert len(res.causal_chain) >= 4

    roles = [node.role for node in res.causal_chain]
    assert "ROOT_CAUSE" in roles
    assert "PROPAGATION_HOP" in roles
    assert "SURFACE_SYMPTOM" in roles

    # Ensure hierarchy order: ROOT_CAUSE comes before PROPAGATION_HOP which comes before SURFACE_SYMPTOM
    rc_indices = [i for i, r in enumerate(roles) if r == "ROOT_CAUSE"]
    prop_indices = [i for i, r in enumerate(roles) if r == "PROPAGATION_HOP"]
    sym_indices = [i for i, r in enumerate(roles) if r == "SURFACE_SYMPTOM"]

    assert min(rc_indices) <= min(prop_indices)
    assert min(prop_indices) <= min(sym_indices)

    # Verify anti-patterns extracted from persistent Hindsight memory
    assert len(res.known_anti_patterns) >= 1
    assert any("Restarted checkout-api pods" in p for p in res.known_anti_patterns)


@pytest.mark.asyncio
async def test_known_related_unknown_detection_with_hindsight_reflect(
    db_session: AsyncSession, memory_service: HindsightMemoryService
):
    """2. Verify correlate_incident integrates Hindsight reflect synthesis and differentiates KNOWN vs UNKNOWN."""
    # Known incident matching SAMPLE_INCIDENT_POSTGRES
    inc_known = IncidentModel(
        id="INC-2026-0502",
        source="ALERT",
        title="PostgreSQL Connection Pool Exhaustion on checkout-api",
        description="HTTP 503 Service Unavailable, pool saturated 100/100",
        cloud_provider="k8s-sim",
        service="checkout-api",
        environment="staging",
        severity="SEV2",
        state="INVESTIGATING",
        symptoms=[
            "HTTP 503 Service Unavailable on /checkout endpoint",
            "FATAL: remaining connection slots are reserved for non-replication superuser connections",
            "Connection pool saturation reached 100/100 connections",
        ],
        categories=["database", "config"],
    )
    db_session.add(inc_known)

    # Unknown incident with novel symptoms on novel service (Calico BGP routing failure)
    inc_unknown = IncidentModel(
        id="INC-2026-0503",
        source="ALERT",
        title="Calico CNI BGP connection dropped",
        description="BGP peering session dropped on kube-system nodes",
        cloud_provider="k8s-sim",
        service="kube-system",
        environment="prod",
        severity="SEV1",
        state="INVESTIGATING",
        symptoms=["BGP connection reset by peer", "vxlan.calico tunnel degraded"],
        categories=["network"],
    )
    db_session.add(inc_unknown)
    await db_session.flush()

    res_known = await correlator.correlate_incident(db_session, "INC-2026-0502", memory_service)
    assert res_known.knowledge_class == "KNOWN"
    assert res_known.hindsight_refl_synthesis is not None
    assert "Synthesized reflection across" in res_known.hindsight_refl_synthesis

    res_unknown = await correlator.correlate_incident(db_session, "INC-2026-0503", memory_service)
    assert res_unknown.knowledge_class == "UNKNOWN"


@pytest.mark.asyncio
async def test_cross_agent_knowledge_bus_publish_and_recall_with_provenance(
    db_session: AsyncSession, memory_service: HindsightMemoryService
):
    """3. Verify CrossAgentKnowledgeBus enables inter-agent sharing with unverified provenance in investigations bank."""
    bus = CrossAgentKnowledgeBus()

    # Agent A05 publishes an insight targeting A03 and A09
    insight = await bus.publish_insight(
        session=db_session,
        incident_id="INC-2026-0504",
        source_agent_id="A05",
        target_agent_ids=["A03", "A09"],
        service="checkout-api",
        category="config",
        summary="ConfigMap update revision 7f3a reduced DB_POOL_MAX to 20, likely inducing connection starvation",
        memory_service=memory_service,
        provenance="UNVERIFIED",
    )

    assert insight.insight_id.startswith("INS-")
    assert insight.provenance == "UNVERIFIED"
    assert insight.source_agent_id == "A05"
    assert "A03" in insight.target_agent_ids

    # Query insights for target agent A03
    retrieved = await bus.get_insights(
        session=db_session,
        memory_service=memory_service,
        incident_id="INC-2026-0504",
        target_agent_id="A03",
    )

    assert len(retrieved) >= 1
    assert any("DB_POOL_MAX to 20" in ins.summary for ins in retrieved)

    # Check unverified candidate was retained into Hindsight investigations bank
    inv_bank = memory_service._client.banks.get("iir-investigations", [])
    assert any("Insight from A05 on checkout-api" in rec["content"] for rec in inv_bank)


@pytest.mark.asyncio
async def test_intelligent_runbook_generator_includes_anti_patterns_and_5_phases(
    db_session: AsyncSession, memory_service: HindsightMemoryService
):
    """4. Verify runbook generator exposes all 5 phases, includes 'DO NOT' anti-pattern warnings, and generates valid markdown."""
    incident = IncidentModel(
        id="INC-2026-0505",
        source="ALERT",
        title="PostgreSQL connection exhaustion on checkout-api",
        description="Checkout 503 errors caused by DB connection exhaustion",
        cloud_provider="k8s-sim",
        service="checkout-api",
        environment="staging",
        severity="SEV2",
        state="INVESTIGATING",
        symptoms=[
            "HTTP 503 rate elevated",
            "Connection pool saturation reached 100/100 connections",
        ],
        categories=["database", "config"],
        knowledge_class="KNOWN",
        root_cause_summary="DB_POOL_MAX was lowered from 100 to 20 in deploy 7f3a",
    )
    db_session.add(incident)

    params = {"target": "deployment/checkout-api", "revision": "7f3a"}
    action = ActionModel(
        id="ACT-0505-ROLLBACK",
        incident_id="INC-2026-0505",
        proposed_by="A05",
        tool="kubectl_rollout_undo",
        parameters=params,
        target_resources=["deployment/checkout-api"],
        rationale="Roll back faulty configuration deployment 7f3a",
        risk_level=2,
        idempotency_key="idemp-0505-runbook",
        recovery_mechanism="STATE_EXPORT",
        status="PROPOSED",
        parameters_hash=compute_canonical_parameters_hash(params),
    )
    db_session.add(action)
    await db_session.commit()

    async def override_get_db_session():
        yield db_session

    from backend.app.api.v1.endpoints import incidents as incidents_ep

    incidents_ep._memory_service = memory_service
    app.dependency_overrides[get_db_session] = override_get_db_session

    token = create_access_token("lead_sre", UserRole.ENGINEER)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get(
            "/api/v1/incidents/INC-2026-0505/runbook",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert res.status_code == 200
        data = res.json()

        assert data["incident_id"] == "INC-2026-0505"
        assert len(data["steps"]) >= 5

        # Check all 5 execution phases exist
        phases = [st["phase"] for st in data["steps"]]
        assert "PRE_FLIGHT" in phases
        assert "DIAGNOSIS" in phases
        assert "REMEDIATION" in phases
        assert "VERIFICATION" in phases
        assert "ROLLBACK" in phases

        # Check anti-pattern warnings contain explicit DO NOT
        assert len(data["do_not_execute_warnings"]) >= 1
        assert any(w.startswith("DO NOT") for w in data["do_not_execute_warnings"])

        # Check markdown content formatting
        md = data["markdown_content"]
        assert "# Intelligent Incident Runbook:" in md
        assert "## 5-Phase Execution Plan" in md
        assert "DO NOT EXECUTE" in md

    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_automated_postmortem_generator_after_resolution_and_rollback(
    db_session: AsyncSession, memory_service: HindsightMemoryService
):
    """5. Verify PostMortemGenerator generates timeline from audit trail, reflects lessons, and lists rolled-back actions."""
    incident = IncidentModel(
        id="INC-2026-0506",
        source="ALERT",
        title="Postgres connection exhaustion and failed patch",
        description="Checkout API 503s",
        cloud_provider="k8s-sim",
        service="checkout-api",
        environment="staging",
        severity="SEV2",
        state="CLOSED",
        verification_status="PASSED",
        symptoms=["HTTP 503", "Pool at 100/100"],
        categories=["database", "config"],
        knowledge_class="KNOWN",
        root_cause_summary="DB_POOL_MAX lowered to 20 in deploy 7f3a",
        resolution_summary="Rollout undo to revision 7f39; pool stabilized at 32%",
    )
    db_session.add(incident)

    # Add rolled-back action
    act = ActionModel(
        id="ACT-0506-RESTART",
        incident_id="INC-2026-0506",
        proposed_by="A04",
        tool="kubectl_restart_pod",
        parameters={"pod": "checkout-api-xxx"},
        target_resources=["pod/checkout-api-xxx"],
        rationale="Blind pod restart attempt",
        risk_level=1,
        idempotency_key="idemp-0506-restart",
        recovery_mechanism="REVERSE_OPERATION",
        status="ROLLED_BACK",
        parameters_hash="sha256:restart_hash",
    )
    db_session.add(act)

    # Add recovery point snapshot
    snp = RecoveryPointModel(
        id="SNP-0506-01",
        action_id="ACT-0506-RESTART",
        resource_id="deployment/checkout-api",
        recovery_type="STATE_EXPORT",
        storage_location="s3://recovery/snp-0506.json",
        checksum="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        verified_restorable=True,
    )
    db_session.add(snp)

    # Log sequential audit records
    audit_service = AuditHashChainService()
    await audit_service.log_event(
        session=db_session,
        actor="system",
        event_type="INCIDENT_CREATED",
        incident_id="INC-2026-0506",
        payload={"title": incident.title, "severity": "SEV2"},
    )
    await audit_service.log_event(
        session=db_session,
        actor="A04",
        event_type="ACTION_PROPOSED",
        incident_id="INC-2026-0506",
        action_id="ACT-0506-RESTART",
        payload={"tool": "kubectl_restart_pod", "proposed_by": "A04"},
    )
    await audit_service.log_event(
        session=db_session,
        actor="supervisor_snapshot",
        event_type="SNAPSHOT_CAPTURED",
        incident_id="INC-2026-0506",
        action_id="ACT-0506-RESTART",
        payload={"recovery_point_id": "SNP-0506-01", "resource_id": "deployment/checkout-api"},
    )
    await audit_service.log_event(
        session=db_session,
        actor="supervisor_rollback",
        event_type="ACTION_ROLLED_BACK",
        incident_id="INC-2026-0506",
        action_id="ACT-0506-RESTART",
        payload={"reason": "Connection pool immediately re-saturated upon pod restart", "action_id": "ACT-0506-RESTART"},
    )
    await audit_service.log_event(
        session=db_session,
        actor="sre_approver",
        event_type="INCIDENT_RESOLUTION_CONFIRMED",
        incident_id="INC-2026-0506",
        payload={"confirmed_by": "sre_approver", "notes": "Rollout undo succeeded"},
    )

    await db_session.commit()

    async def override_get_db_session():
        yield db_session

    from backend.app.api.v1.endpoints import incidents as incidents_ep

    incidents_ep._memory_service = memory_service
    app.dependency_overrides[get_db_session] = override_get_db_session

    token = create_access_token("auditor_bob", UserRole.VIEWER)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get(
            "/api/v1/incidents/INC-2026-0506/postmortem",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert res.status_code == 200
        pm = res.json()

        assert pm["incident_id"] == "INC-2026-0506"
        assert pm["state"] == "CLOSED"
        assert pm["verification_status"] == "PASSED"

        # Check chronological audit timeline
        assert len(pm["timeline"]) >= 5
        event_types = [t["event_type"] for t in pm["timeline"]]
        assert "INCIDENT_CREATED" in event_types
        assert "ACTION_ROLLED_BACK" in event_types
        assert "INCIDENT_RESOLUTION_CONFIRMED" in event_types

        # Check rolled-back actions
        assert len(pm["failed_or_rolled_back_actions"]) >= 1
        assert any("ACT-0506-RESTART" in a for a in pm["failed_or_rolled_back_actions"])

        # Check Hindsight lessons synthesized
        assert len(pm["hindsight_lessons"]) > 20

        # Check Markdown sections
        md = pm["markdown_content"]
        assert "# Incident Post-Mortem:" in md
        assert "## 1. Executive Summary" in md
        assert "## 4. Chronological Audit Timeline" in md
        assert "## 5. Remediation, Snapshots & Rollbacks" in md
        assert "## 6. Hindsight Institutional Lessons & Action Items" in md

    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_change_impact_analyzer_computes_blast_radius_and_sla_risk(db_session: AsyncSession):
    """6. Verify ChangeImpactAnalyzer maps service dependency graph, scores blast radius, and defines safeguards."""
    incident = IncidentModel(
        id="INC-2026-0507",
        source="ALERT",
        title="PostgreSQL degradation affecting checkout and cart services",
        description="DB lock contention on postgres-db",
        cloud_provider="k8s-sim",
        service="postgres-db",
        environment="staging",
        severity="SEV2",
        state="INVESTIGATING",
        symptoms=["Query latency elevated", "Deadlocks detected"],
        categories=["database"],
    )
    db_session.add(incident)

    fnd = FindingModel(
        id="FND-0507-A05",
        incident_id="INC-2026-0507",
        agent_id="A05",
        kind="CONFIRMED_FACT",
        statement="Configuration modification: DB_POOL_MAX lowered to 20 in deployment revision 7f3a",
        confidence=0.95,
        evidence=[],
    )
    db_session.add(fnd)
    await db_session.commit()

    async def override_get_db_session():
        yield db_session

    app.dependency_overrides[get_db_session] = override_get_db_session

    token = create_access_token("sre_eng", UserRole.ENGINEER)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get(
            "/api/v1/incidents/INC-2026-0507/change-impact",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert res.status_code == 200
        impact = res.json()

        assert impact["incident_id"] == "INC-2026-0507"
        assert impact["service"] == "postgres-db"

        # Check detected change
        assert len(impact["detected_changes"]) >= 1
        assert any("revision 7f3a" in c or "DB_POOL_MAX" in c for c in impact["detected_changes"])

        # Check downstream blast radius contains dependents
        downstream = impact["downstream_blast_radius"]
        assert "checkout-api" in downstream or "api-gateway" in downstream

        # Check blast radius score and risk
        assert impact["blast_radius_score"] >= 0.5
        assert impact["sla_breach_risk"] in ("HIGH", "CRITICAL")

        # Check recommended safeguards
        assert len(impact["recommended_safeguards"]) >= 3
        assert any("SNP-" in s or "snapshot" in s.lower() for s in impact["recommended_safeguards"])
        assert any("approval" in s.lower() for s in impact["recommended_safeguards"])

    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_recovery_verification_summary_in_postmortem_and_correlation(
    db_session: AsyncSession, memory_service: HindsightMemoryService
):
    """7. Verify recovery verification status (PASSED) and recovery point snapshots are reflected accurately."""
    incident = IncidentModel(
        id="INC-2026-0508",
        source="ALERT",
        title="High latency on cart-service",
        description="Redis eviction spike",
        cloud_provider="k8s-sim",
        service="cart-service",
        environment="staging",
        severity="SEV3",
        state="CLOSED",
        verification_status="PASSED",
        symptoms=["Redis eviction rate spiked", "p99 latency 450ms"],
        categories=["database", "traffic"],
        root_cause_summary="Redis cache eviction burst due to TTL policy change",
        resolution_summary="Reverted TTL policy and stabilized eviction rate",
    )
    db_session.add(incident)

    act = ActionModel(
        id="ACT-0508-FIX",
        incident_id="INC-2026-0508",
        proposed_by="A03",
        tool="update_redis_ttl",
        parameters={"ttl_seconds": 3600},
        target_resources=["redis-cluster/cart"],
        rationale="Restore stable TTL policy",
        risk_level=1,
        idempotency_key="idemp-0508-fix",
        recovery_mechanism="REVERSE_OPERATION",
        status="VERIFIED",
        parameters_hash="sha256:redis_hash",
    )
    db_session.add(act)

    snp = RecoveryPointModel(
        id="SNP-0508-01",
        action_id="ACT-0508-FIX",
        resource_id="redis-cluster/cart",
        recovery_type="STATE_EXPORT",
        storage_location="s3://recovery/snp-0508.json",
        checksum="11223344556677889900aabbccddeeff11223344556677889900aabbccddeeff",
        verified_restorable=True,
    )
    db_session.add(snp)
    await db_session.commit()

    pm = await postmortem_generator.generate_postmortem(db_session, "INC-2026-0508", memory_service)
    assert pm.verification_status == "PASSED"
    assert "SNP-0508-01" in pm.markdown_content
    assert "verified_restorable: `True`" in pm.markdown_content


@pytest.mark.asyncio
async def test_intelligence_endpoints_404_and_rbac_protection(db_session: AsyncSession):
    """8. Verify all 4 intelligence endpoints return 401 unauthenticated and 404 for nonexistent incidents."""
    async def override_get_db_session():
        yield db_session

    app.dependency_overrides[get_db_session] = override_get_db_session

    endpoints = ["postmortem", "correlation", "runbook", "change-impact"]
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Unauthenticated requests -> 401
        for ep in endpoints:
            res = await client.get(f"/api/v1/incidents/INC-NONEXISTENT/{ep}")
            assert res.status_code == 401

        # 2. Authenticated requests with non-existent incident -> 404
        token = create_access_token("valid_viewer", UserRole.VIEWER)
        for ep in endpoints:
            res = await client.get(
                f"/api/v1/incidents/INC-NONEXISTENT/{ep}",
                headers={"Authorization": f"Bearer {token}"},
            )
            assert res.status_code == 404
            data = res.json()
            assert "detail" in data
            assert "not found" in data["detail"].lower()

    app.dependency_overrides.clear()

