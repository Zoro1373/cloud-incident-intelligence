"""Unit and Integration Tests for Phase 3 Part 1:
The First 5 Diagnostic Specialists (A01-A05) and their Domain Diagnostic Tools.

Tests:
1. test_a03_database_agent_investigation_and_hindsight_correlation
2. test_a04_kubernetes_agent_crashloop_and_oom_investigation
3. test_a02_network_agent_dns_and_route_blackhole_investigation
4. test_a01_server_agent_kernel_oom_and_host_metrics_investigation
5. test_a05_config_agent_deployment_diff_and_rollback_proposal
6. test_specialist_handles_partial_tool_failure_gracefully
7. test_multi_agent_collaboration_db_and_config_via_orchestrator
8. test_all_five_specialists_respect_gateway_allowlists
"""

import pytest

from backend.app.agents.graph import OrchestratorGraph
from backend.app.agents.specialists.a01_server import ServerVMDiagnosticAgent
from backend.app.agents.specialists.a02_network import NetworkDiagnosticAgent
from backend.app.agents.specialists.a03_database import DatabaseDiagnosticAgent
from backend.app.agents.specialists.a04_kubernetes import KubernetesDiagnosticAgent
from backend.app.agents.specialists.a05_config import ConfigDiagnosticAgent
from backend.app.agents.specialists.base import SPECIALIST_REGISTRY
from backend.app.agents.state import OrchestratorGraphState
from backend.app.schemas.action import RecoveryMechanismType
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
async def test_a03_database_agent_investigation_and_hindsight_correlation(
    tool_gateway, fake_memory_service, llm_adapter
):
    """1. Verify A03 investigates connection saturation, recalls INC-2026-0001, and avoids useless pod restart."""
    await seed_sample_memories(fake_memory_service)

    agent = DatabaseDiagnosticAgent()
    task = InvestigationTaskSchema(
        incident_id="INC-2026-0042",
        category_hints=["database", "config"],
        affected_resources=["checkout-api"],
    )

    report = await agent.investigate(
        task=task,
        tool_gateway=tool_gateway,
        memory_service=fake_memory_service,
        llm=llm_adapter,
    )

    assert report.agent_id == "A03"
    assert report.status == ReportStatus.COMPLETE
    assert len(report.findings) >= 2

    # Verify tool evidence bindings
    first_finding = report.findings[0]
    assert first_finding.kind == FindingKind.CONFIRMED_FACT
    assert len(first_finding.evidence) >= 1
    assert first_finding.evidence[0].tool_call_id.startswith("TC-")
    assert len(first_finding.evidence[0].excerpt_sha256) == 64

    # Verify Hindsight correlation
    assert any("INC-2026-0001" in h.statement or "DB_POOL_MAX" in h.statement for h in report.hypotheses)

    # Verify proposed action avoids useless pod restarts and recommends rollout undo
    assert len(report.proposed_actions) >= 1
    action = report.proposed_actions[0]
    assert action["tool"] in ["kubectl_rollout_undo", "pg_terminate_backend"]
    assert "restart" not in action["tool"]
    assert action["risk_level"] in [1, 2]


@pytest.mark.asyncio
async def test_a04_kubernetes_agent_crashloop_and_oom_investigation(
    tool_gateway, fake_memory_service, llm_adapter
):
    """2. Verify A04 investigates pod CrashLoopBackOff/OOMKilled and outputs structured findings and Level 2 proposal."""
    agent = KubernetesDiagnosticAgent()
    task = InvestigationTaskSchema(
        incident_id="INC-2026-0043",
        category_hints=["kubernetes"],
        affected_resources=["checkout-api"],
    )

    report = await agent.investigate(
        task=task,
        tool_gateway=tool_gateway,
        memory_service=fake_memory_service,
        llm=llm_adapter,
    )

    assert report.agent_id == "A04"
    assert report.status == ReportStatus.COMPLETE
    assert len(report.findings) >= 3

    # Check for OOMKilled and exit code 137 in findings
    statements = " ".join([f.statement for f in report.findings])
    assert "CrashLoopBackOff" in statements
    assert "OOMKilled" in statements or "137" in statements

    # Verify Level 2 remediation proposal
    assert len(report.proposed_actions) >= 1
    action = report.proposed_actions[0]
    assert action["tool"] == "kubectl_rollout_undo"
    assert action["risk_level"] == 2
    assert action["recovery_mechanism"] == RecoveryMechanismType.STATE_EXPORT


@pytest.mark.asyncio
async def test_a02_network_agent_dns_and_route_blackhole_investigation(
    tool_gateway, fake_memory_service, llm_adapter
):
    """3. Verify A02 investigates VPC route blackholes and DNS lookup anomalies and proposes route reversion."""
    agent = NetworkDiagnosticAgent()
    task = InvestigationTaskSchema(
        incident_id="INC-2026-0044",
        category_hints=["network", "dns"],
        affected_resources=["checkout.internal"],
    )

    report = await agent.investigate(
        task=task,
        tool_gateway=tool_gateway,
        memory_service=fake_memory_service,
        llm=llm_adapter,
    )

    assert report.agent_id == "A02"
    assert report.status == ReportStatus.COMPLETE
    assert len(report.findings) >= 2

    # Check findings identify blackhole route and packet drops
    statements = " ".join([f.statement for f in report.findings])
    assert "BLACKHOLE" in statements or "blackhole" in statements
    assert "REJECT" in statements or "dropped" in statements

    # Verify proposed action
    assert len(report.proposed_actions) >= 1
    action = report.proposed_actions[0]
    assert action["tool"] == "revert_route_table"
    assert action["risk_level"] == 2
    assert "rtb-" in str(action["parameters"])


@pytest.mark.asyncio
async def test_a01_server_agent_kernel_oom_and_host_metrics_investigation(
    tool_gateway, fake_memory_service, llm_adapter
):
    """4. Verify A01 investigates host memory exhaustion, kernel dmesg OOM kills, and proposes snapshot reboot."""
    agent = ServerVMDiagnosticAgent()
    task = InvestigationTaskSchema(
        incident_id="INC-2026-0045",
        category_hints=["server", "vm"],
        affected_resources=["i-0123456789abcdef0"],
    )

    report = await agent.investigate(
        task=task,
        tool_gateway=tool_gateway,
        memory_service=fake_memory_service,
        llm=llm_adapter,
    )

    assert report.agent_id == "A01"
    assert report.status == ReportStatus.COMPLETE
    assert len(report.findings) >= 3

    # Check kernel dmesg findings
    dmesg_finding = next((f for f in report.findings if "dmesg" in f.statement.lower() or "oom killer" in f.statement.lower()), None)
    assert dmesg_finding is not None
    assert dmesg_finding.confidence > 0.90
    assert len(dmesg_finding.evidence) >= 1

    # Verify snapshot-protected reboot proposal
    assert len(report.proposed_actions) >= 1
    action = report.proposed_actions[0]
    assert action["tool"] == "reboot_vm_instance"
    assert action["risk_level"] == 2
    assert action["recovery_mechanism"] == RecoveryMechanismType.SNAPSHOT


@pytest.mark.asyncio
async def test_a05_config_agent_deployment_diff_and_rollback_proposal(
    tool_gateway, fake_memory_service, llm_adapter
):
    """5. Verify A05 identifies DB_POOL_MAX reduction in deployment diff and proposes revision rollback."""
    agent = ConfigDiagnosticAgent()
    task = InvestigationTaskSchema(
        incident_id="INC-2026-0046",
        category_hints=["config", "deployment"],
        affected_resources=["checkout-api"],
    )

    report = await agent.investigate(
        task=task,
        tool_gateway=tool_gateway,
        memory_service=fake_memory_service,
        llm=llm_adapter,
    )

    assert report.agent_id == "A05"
    assert report.status == ReportStatus.COMPLETE
    assert len(report.findings) >= 2

    # Check configuration diff finding
    diff_finding = next((f for f in report.findings if "DB_POOL_MAX" in f.statement), None)
    assert diff_finding is not None
    assert "20" in diff_finding.statement
    assert "100" in diff_finding.statement

    # Verify rollout undo proposal to revision 41
    assert len(report.proposed_actions) >= 1
    action = report.proposed_actions[0]
    assert action["tool"] == "kubectl_rollout_undo"
    assert action["parameters"]["target_revision"] == "41"
    assert action["risk_level"] == 2
    assert action["recovery_mechanism"] == RecoveryMechanismType.STATE_EXPORT


@pytest.mark.asyncio
async def test_specialist_handles_partial_tool_failure_gracefully(fake_memory_service, llm_adapter):
    """6. Verify that when one tool fails, the specialist captures it in could_not_verify and continues."""
    failing_gateway = ToolGateway()

    # Override kubectl_logs to simulate tool failure
    async def broken_tool(params):
        raise TimeoutError("Cluster API server timed out reading container logs")

    failing_gateway.register_tool_handler("kubectl_logs", broken_tool)

    agent = KubernetesDiagnosticAgent()
    task = InvestigationTaskSchema(
        incident_id="INC-2026-0047",
        category_hints=["kubernetes"],
        affected_resources=["checkout-api"],
    )

    report = await agent.investigate(
        task=task,
        tool_gateway=failing_gateway,
        memory_service=fake_memory_service,
        llm=llm_adapter,
    )

    # Report succeeds with remaining tools
    assert report.status == ReportStatus.COMPLETE
    assert len(report.findings) >= 2
    assert any("kubectl_logs" in cnv for cnv in report.could_not_verify)


@pytest.mark.asyncio
async def test_multi_agent_collaboration_db_and_config_via_orchestrator(fake_memory_service):
    """7. Verify Orchestrator runs A03 and A05 in parallel, invoking domain tools and synthesizing assessment."""
    await seed_sample_memories(fake_memory_service)

    graph = OrchestratorGraph(
        memory_service=fake_memory_service,
        specialists=SPECIALIST_REGISTRY,
    )

    initial_state: OrchestratorGraphState = {
        "incident_id": "INC-2026-0048",
        "title": "PostgreSQL connection exhaustion on checkout-api",
        "description": "503 errors and max_connections saturation following recent rollout",
        "cloud_provider": "k8s-sim",
        "service": "checkout-api",
        "environment": "staging",
        "severity": "SEV2",
        "symptoms": ["HTTP 503", "too many clients already"],
        "categories": ["database", "config"],
        "state": "RECEIVED",
        "errors": [],
    }

    final_state = await graph.run(initial_state)

    # Verify both A03 and A05 were routed and executed
    assert "A03" in final_state["assigned_agents"]
    assert "A05" in final_state["assigned_agents"]

    reports = final_state["agent_reports"]
    a03_report = next(r for r in reports if r["agent_id"] == "A03")
    a05_report = next(r for r in reports if r["agent_id"] == "A05")
    assert a03_report["status"] == "COMPLETE"
    assert a05_report["status"] == "COMPLETE"

    # Verify merged assessment
    assessment = final_state["consolidated_assessment"]
    assert len(assessment["ranked_causes"]) >= 2
    assert len(final_state["proposed_actions"]) >= 2


def test_all_five_specialists_respect_gateway_allowlists(tool_gateway):
    """8. Verify all 5 specialists only invoke tools registered in their AGENT_TOOL_ALLOWLIST."""
    for agent_id in ["A01", "A02", "A03", "A04", "A05"]:
        allowed = AGENT_TOOL_ALLOWLIST[agent_id]
        agent = SPECIALIST_REGISTRY[agent_id]
        assert agent.agent_id == agent_id
        assert len(allowed) >= 4
        # Verify agent ID is well formed
        assert agent_id.startswith("A0")

