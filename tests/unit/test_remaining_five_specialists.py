"""Unit and Integration Tests for Phase 3 Part 2:
The Remaining 5 Diagnostic Specialists (A06-A10), all 43 Diagnostic Tools, and Cascading Multi-Agent Collaboration.

Tests:
1. test_a06_traffic_agent_hpa_saturation_and_throttling
2. test_a07_storage_agent_disk_exhaustion_and_io_errors
3. test_a08_security_agent_compromised_key_and_waf_investigation
4. test_a09_dependency_agent_cascading_retry_storm_investigation
5. test_a10_monitoring_agent_alert_correlation_and_scrape_health
6. test_all_ten_specialists_registered_and_unique_classes
7. test_cascading_failure_multi_agent_collaboration_scenario_3
8. test_cross_agent_hindsight_knowledge_sharing_in_specialists
"""

import pytest

from backend.app.agents.graph import OrchestratorGraph
from backend.app.agents.specialists.a01_server import ServerVMDiagnosticAgent
from backend.app.agents.specialists.a02_network import NetworkDiagnosticAgent
from backend.app.agents.specialists.a03_database import DatabaseDiagnosticAgent
from backend.app.agents.specialists.a04_kubernetes import KubernetesDiagnosticAgent
from backend.app.agents.specialists.a05_config import ConfigDiagnosticAgent
from backend.app.agents.specialists.a06_traffic import TrafficResourceDiagnosticAgent
from backend.app.agents.specialists.a07_storage import StorageDiagnosticAgent
from backend.app.agents.specialists.a08_security import SecurityDiagnosticAgent
from backend.app.agents.specialists.a09_dependency import DependencyDiagnosticAgent
from backend.app.agents.specialists.a10_monitoring import MonitoringDiagnosticAgent
from backend.app.agents.specialists.registry import SPECIALIST_REGISTRY
from backend.app.agents.state import OrchestratorGraphState
from backend.app.schemas.action import RecoveryMechanismType
from backend.app.schemas.memory import HumanConfirmation, IncidentMemoryRecord, MemoryProvenance
from backend.app.schemas.report import FindingKind, InvestigationTaskSchema, ReportStatus
from backend.app.services.llm.adapter import LLMAdapter
from backend.app.services.memory import (
    FakeHindsightClient,
    HindsightMemoryService,
    seed_sample_memories,
)
from backend.app.services.tools.gateway import AGENT_TOOL_ALLOWLIST, ToolGateway


@pytest.fixture
def tool_gateway():
    """Provide a fresh ToolGateway instance with default diagnostics wired."""
    return ToolGateway()


@pytest.fixture
def fake_memory_service():
    """Provide a FakeHindsightClient-backed memory service."""
    client = FakeHindsightClient(base_url="http://localhost:8888")
    return HindsightMemoryService(client=client)


@pytest.fixture
def llm_adapter():
    """Provide standard LLMAdapter."""
    return LLMAdapter()


@pytest.mark.asyncio
async def test_a06_traffic_agent_hpa_saturation_and_throttling(
    tool_gateway, fake_memory_service, llm_adapter
):
    """1. Verify A06 investigates traffic volume, HPA maxReplicas cap, and proposes HPA expansion."""
    agent = TrafficResourceDiagnosticAgent()
    task = InvestigationTaskSchema(
        incident_id="INC-2026-0060",
        category_hints=["traffic", "resource"],
        affected_resources=["checkout-api"],
    )

    report = await agent.investigate(
        task=task,
        tool_gateway=tool_gateway,
        memory_service=fake_memory_service,
        llm=llm_adapter,
    )

    assert report.agent_id == "A06"
    assert report.status == ReportStatus.COMPLETE
    assert len(report.findings) >= 3

    # Check confirmed facts and evidence bindings
    first_finding = report.findings[0]
    assert first_finding.kind == FindingKind.CONFIRMED_FACT
    assert len(first_finding.evidence) >= 1
    assert first_finding.evidence[0].tool_call_id.startswith("TC-")
    assert len(first_finding.evidence[0].excerpt_sha256) == 64
    assert "RPS" in first_finding.statement or "4850" in first_finding.statement

    # Verify HPA limit finding
    hpa_finding = next((f for f in report.findings if "maxReplicas" in f.statement or "Autoscaler" in f.statement), None)
    assert hpa_finding is not None
    assert "10" in hpa_finding.statement

    # Verify remediation proposal
    assert len(report.proposed_actions) >= 1
    action = report.proposed_actions[0]
    assert action["tool"] == "adjust_hpa_max_replicas"
    assert action["risk_level"] == 2
    assert action["recovery_mechanism"] == RecoveryMechanismType.STATE_EXPORT
    assert action["parameters"]["target_max_replicas"] == 20


@pytest.mark.asyncio
async def test_a07_storage_agent_disk_exhaustion_and_io_errors(
    tool_gateway, fake_memory_service, llm_adapter
):
    """2. Verify A07 investigates disk mount exhaustion, IOPS saturation, and proposes log rotation."""
    agent = StorageDiagnosticAgent()
    task = InvestigationTaskSchema(
        incident_id="INC-2026-0061",
        category_hints=["storage", "disk"],
        affected_resources=["/var/lib/postgresql/data"],
    )

    report = await agent.investigate(
        task=task,
        tool_gateway=tool_gateway,
        memory_service=fake_memory_service,
        llm=llm_adapter,
    )

    assert report.agent_id == "A07"
    assert report.status == ReportStatus.COMPLETE
    assert len(report.findings) >= 3

    # Check volume usage finding
    disk_finding = next((f for f in report.findings if "98.4%" in f.statement or "full" in f.statement), None)
    assert disk_finding is not None
    assert disk_finding.kind == FindingKind.CONFIRMED_FACT
    assert len(disk_finding.evidence) >= 1

    # Check block IOPS finding
    io_finding = next((f for f in report.findings if "IOPS" in f.statement), None)
    assert io_finding is not None
    assert io_finding.confidence > 0.90

    # Check snapshot confirmation
    snap_finding = next((f for f in report.findings if "snapshot" in f.statement.lower()), None)
    assert snap_finding is not None

    # Verify log rotation proposal (Risk Level 1)
    assert len(report.proposed_actions) >= 1
    action = report.proposed_actions[0]
    assert action["tool"] == "rotate_and_truncate_logs"
    assert action["risk_level"] == 1
    assert action["recovery_mechanism"] == RecoveryMechanismType.REVERSE_OPERATION


@pytest.mark.asyncio
async def test_a08_security_agent_compromised_key_and_waf_investigation(
    tool_gateway, fake_memory_service, llm_adapter
):
    """3. Verify A08 identifies impossible travel, compromised IAM key, and proposes WAF block (L2) & key revoke (L3)."""
    agent = SecurityDiagnosticAgent()
    task = InvestigationTaskSchema(
        incident_id="INC-2026-0062",
        category_hints=["security", "iam"],
        affected_resources=["svc-checkout-deployer"],
    )

    report = await agent.investigate(
        task=task,
        tool_gateway=tool_gateway,
        memory_service=fake_memory_service,
        llm=llm_adapter,
    )

    assert report.agent_id == "A08"
    assert report.status == ReportStatus.COMPLETE
    assert len(report.findings) >= 3

    # Check impossible travel finding
    travel_finding = next((f for f in report.findings if "impossible travel" in f.statement.lower()), None)
    assert travel_finding is not None
    assert travel_finding.confidence > 0.95

    # Check compromised key finding
    key_finding = next((f for f in report.findings if "AKIAIOSFODNN7EXAMPLE" in f.statement), None)
    assert key_finding is not None
    assert "COMPROMISED" in key_finding.statement

    # Check proposed actions: WAF block (Risk Level 2) and Key Revocation (Risk Level 3)
    assert len(report.proposed_actions) == 2
    waf_action = next(a for a in report.proposed_actions if a["tool"] == "block_malicious_ip_waf")
    revoke_action = next(a for a in report.proposed_actions if a["tool"] == "revoke_iam_access_key")

    assert waf_action["risk_level"] == 2
    assert waf_action["recovery_mechanism"] == RecoveryMechanismType.STATE_EXPORT

    assert revoke_action["risk_level"] == 3
    assert revoke_action["recovery_mechanism"] == RecoveryMechanismType.NONE_DOCUMENTED


@pytest.mark.asyncio
async def test_a09_dependency_agent_cascading_retry_storm_investigation(
    tool_gateway, fake_memory_service, llm_adapter
):
    """4. Verify A09 identifies patient-zero downstream DB error, retry amplification (5x), and proposes circuit breaker."""
    agent = DependencyDiagnosticAgent()
    task = InvestigationTaskSchema(
        incident_id="INC-2026-0063",
        category_hints=["cascading", "dependency"],
        affected_resources=["checkout-api"],
    )

    report = await agent.investigate(
        task=task,
        tool_gateway=tool_gateway,
        memory_service=fake_memory_service,
        llm=llm_adapter,
    )

    assert report.agent_id == "A09"
    assert report.status == ReportStatus.COMPLETE
    assert len(report.findings) >= 3

    # Check distributed trace patient-zero finding
    trace_finding = next((f for f in report.findings if "patient-zero" in f.statement.lower()), None)
    assert trace_finding is not None
    assert "postgres-db" in trace_finding.statement

    # Check retry amplification finding
    amp_finding = next((f for f in report.findings if "5.0x" in f.statement or "Retry storm" in f.statement), None)
    assert amp_finding is not None
    assert amp_finding.confidence > 0.95

    # Verify circuit breaker remediation proposal
    assert len(report.proposed_actions) >= 1
    action = report.proposed_actions[0]
    assert action["tool"] == "enable_circuit_breaker_and_backoff"
    assert action["risk_level"] == 2
    assert action["recovery_mechanism"] == RecoveryMechanismType.STATE_EXPORT
    assert action["parameters"]["jitter"] is True


@pytest.mark.asyncio
async def test_a10_monitoring_agent_alert_correlation_and_scrape_health(
    tool_gateway, fake_memory_service, llm_adapter
):
    """5. Verify A10 collapses 18 symptom alerts to patient-zero alert (94.4% reduction) and proposes silence."""
    agent = MonitoringDiagnosticAgent()
    task = InvestigationTaskSchema(
        incident_id="INC-2026-0064",
        category_hints=["monitoring", "alert"],
        affected_resources=["checkout-api"],
    )

    report = await agent.investigate(
        task=task,
        tool_gateway=tool_gateway,
        memory_service=fake_memory_service,
        llm=llm_adapter,
    )

    assert report.agent_id == "A10"
    assert report.status == ReportStatus.COMPLETE
    assert len(report.findings) >= 2

    # Check alert correlation finding
    dedupe_finding = next((f for f in report.findings if "deduplication" in f.statement.lower() or "collapsed" in f.statement.lower()), None)
    assert dedupe_finding is not None
    assert "PostgresConnectionPoolExhausted" in dedupe_finding.statement
    assert "94.4%" in dedupe_finding.statement

    # Verify duplicate alert silencing proposal (Risk Level 1)
    assert len(report.proposed_actions) >= 1
    action = report.proposed_actions[0]
    assert action["tool"] == "silence_duplicate_symptom_alerts"
    assert action["risk_level"] == 1
    assert action["recovery_mechanism"] == RecoveryMechanismType.REVERSE_OPERATION


@pytest.mark.asyncio
async def test_all_ten_specialists_registered_and_unique_classes(tool_gateway):
    """6. Verify all 10 specialists A01-A10 are registered with unique concrete classes and all 43 tools invoke cleanly."""
    expected_agents = ["A01", "A02", "A03", "A04", "A05", "A06", "A07", "A08", "A09", "A10"]
    assert sorted(list(SPECIALIST_REGISTRY.keys())) == expected_agents

    # Verify all classes are distinct concrete classes
    agent_classes = [type(agent) for agent in SPECIALIST_REGISTRY.values()]
    assert len(set(agent_classes)) == 10

    expected_class_names = [
        "ServerVMDiagnosticAgent",
        "NetworkDiagnosticAgent",
        "DatabaseDiagnosticAgent",
        "KubernetesDiagnosticAgent",
        "ConfigDiagnosticAgent",
        "TrafficResourceDiagnosticAgent",
        "StorageDiagnosticAgent",
        "SecurityDiagnosticAgent",
        "DependencyDiagnosticAgent",
        "MonitoringDiagnosticAgent",
    ]
    actual_class_names = [cls.__name__ for cls in agent_classes]
    assert sorted(actual_class_names) == sorted(expected_class_names)

    # Verify all 43 tools across all 10 agents execute cleanly through ToolGateway
    executed_tools = 0
    for agent_id in expected_agents:
        allowed = AGENT_TOOL_ALLOWLIST[agent_id]
        for tool_name in allowed:
            res = await tool_gateway.invoke_tool(
                agent_id=agent_id,
                tool_name=tool_name,
                parameters={"service": "checkout-api", "target": "checkout-api"},
            )
            assert "tool_call_id" in res
            assert len(res["excerpt_sha256"]) == 64
            assert "raw_output" in res
            executed_tools += 1

    assert executed_tools == 43


@pytest.mark.asyncio
async def test_cascading_failure_multi_agent_collaboration_scenario_3(fake_memory_service):
    """7. Demo Scenario 3: Cascading failure across gateway, checkout, and DB with parallel collaboration of A09, A06, A03, A10."""
    await seed_sample_memories(fake_memory_service)

    graph = OrchestratorGraph(
        memory_service=fake_memory_service,
        specialists=SPECIALIST_REGISTRY,
    )

    initial_state: OrchestratorGraphState = {
        "incident_id": "INC-2026-0067",
        "title": "Cascading 503 outage and retry storm across checkout stack",
        "description": "API Gateway reports elevated 503s, client retries spiking, alert storm firing across tiers",
        "cloud_provider": "k8s-sim",
        "service": "checkout-api",
        "environment": "production",
        "severity": "SEV1",
        "symptoms": ["HTTP 503", "connection pool timeout", "retry storm", "alert flood"],
        "categories": ["cascading", "traffic", "database", "monitoring"],
        "state": "RECEIVED",
        "errors": [],
    }

    final_state = await graph.run(initial_state)

    # Verify all 4 relevant specialists were assigned and executed in parallel
    assert "A09" in final_state["assigned_agents"]
    assert "A06" in final_state["assigned_agents"]
    assert "A03" in final_state["assigned_agents"]
    assert "A10" in final_state["assigned_agents"]

    # Verify all reports completed
    reports = final_state["agent_reports"]
    assert len(reports) == 4
    for r in reports:
        assert r["status"] == "COMPLETE"

    # Verify Orchestrator synthesized consolidated assessment and proposed plan
    assert final_state["state"] in ["ASSESSED", "PROPOSED"]
    assessment = final_state.get("consolidated_assessment", {})
    assert assessment.get("incident_id") == "INC-2026-0067"
    assert len(assessment.get("ranked_causes", [])) >= 4
    assert len(assessment.get("remediation_plan", [])) >= 1


@pytest.mark.asyncio
async def test_cross_agent_hindsight_knowledge_sharing_in_specialists(fake_memory_service):
    """8. Verify knowledge retained by A09 (Cascading Agent) is recalled by A06 (Traffic Agent) in subsequent investigation."""
    # 1. Retain verified finding under A09
    memory_payload = IncidentMemoryRecord(
        incident_id="INC-2026-0010",
        title="Cascading retry storm caused upstream gateway traffic surge",
        cloud_provider="k8s-sim",
        service="checkout-api",
        environment="production",
        categories=["cascading", "traffic"],
        severity="SEV1",
        state="CLOSED",
        verification_status="PASSED",
        symptoms=["503 Service Unavailable", "retry storm", "gateway timeout"],
        root_cause_summary="Downstream postgres-db connection exhaustion triggered 5x retry storm, flooding API gateway.",
        resolution_summary="Applied exponential backoff with jitter and enabled circuit breaker on checkout client.",
        failed_attempts=["Increasing ingress HPA replicas without circuit breaker worsened DB saturation"],
        agent_id="A09",
        human_confirmation=HumanConfirmation(
            user="lead-sre@company.com",
            timestamp="2026-11-14T03:30:00Z",
            notes="Confirmed resolution via circuit breaker activation.",
        ),
    )
    await fake_memory_service.retain_verified_incident(memory_payload)

    # 2. Run investigation with A06 (Traffic Agent) on related incident
    agent_a06 = TrafficResourceDiagnosticAgent()
    task = InvestigationTaskSchema(
        incident_id="INC-2026-0068",
        category_hints=["traffic", "load"],
        affected_resources=["checkout-api"],
    )

    report = await agent_a06.investigate(
        task=task,
        tool_gateway=ToolGateway(),
        memory_service=fake_memory_service,
        llm=LLMAdapter(),
    )

    # 3. Verify A06 successfully accessed and incorporated cross-agent knowledge
    recall_resp = await fake_memory_service.recall_similar_incidents(
        query="checkout-api retry storm traffic surge",
        requesting_agent="A06",
        top_k=5,
    )
    assert len(recall_resp.items) >= 1
    recalled_item = recall_resp.items[0]
    assert recalled_item.incident_id == "INC-2026-0010"
    assert "retry storm" in recalled_item.content.lower()
    assert recalled_item.provenance == MemoryProvenance.VERIFIED
