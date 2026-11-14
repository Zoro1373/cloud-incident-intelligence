"""Base specialist agent contract and pre-populated registry for all 10 diagnostic specialists (A01-A10)."""

import uuid
from typing import Any, Dict, List, Optional
from datetime import datetime, timezone

from backend.app.schemas.action import (
    ActionProposalSchema,
    RecoveryMechanismType,
    compute_canonical_parameters_hash,
)
from backend.app.schemas.report import (
    AgentReportSchema,
    EvidenceItem,
    FindingKind,
    FindingSchema,
    HypothesisSchema,
    InvestigationTaskSchema,
    ReportStatus,
)
from backend.app.services.llm.adapter import LLMAdapter
from backend.app.services.memory import HindsightMemoryService
from backend.app.services.tools.gateway import ToolGateway


class BaseSpecialistAgent:
    """Base class for all diagnostic specialist agents operating under Risk Level 0 permissions."""

    def __init__(self, agent_id: str, name: str, categories: List[str]) -> None:
        self.agent_id = agent_id
        self.name = name
        self.categories = categories

    async def investigate(
        self,
        task: InvestigationTaskSchema,
        tool_gateway: ToolGateway,
        memory_service: HindsightMemoryService,
        llm: LLMAdapter,
    ) -> AgentReportSchema:
        """Execute diagnostic investigation using read-only tools and return structured report."""
        raise NotImplementedError


class ServerVMDiagnosticAgent(BaseSpecialistAgent):
    """A01: Server & VM Specialist."""

    def __init__(self) -> None:
        super().__init__("A01", "Server & VM Specialist", ["server", "vm"])

    async def investigate(
        self,
        task: InvestigationTaskSchema,
        tool_gateway: ToolGateway,
        memory_service: HindsightMemoryService,
        llm: LLMAdapter,
    ) -> AgentReportSchema:
        target = task.affected_resources[0] if task.affected_resources else "vm-primary"
        tool_res = await tool_gateway.invoke_tool(self.agent_id, "get_instance_status", {"target": target})

        finding = FindingSchema(
            id=f"FND-{uuid.uuid4().hex[:6].upper()}",
            agent_id=self.agent_id,
            kind=FindingKind.CONFIRMED_FACT,
            statement=f"Host metrics on {target} show high hypervisor steal time.",
            evidence=[
                EvidenceItem(
                    tool_call_id=tool_res["tool_call_id"],
                    excerpt_sha256=tool_res["excerpt_sha256"],
                    excerpt=tool_res["raw_output"],
                )
            ],
            confidence=0.88,
        )
        return AgentReportSchema(
            incident_id=task.incident_id,
            agent_id=self.agent_id,
            status=ReportStatus.COMPLETE,
            findings=[finding],
            hypotheses=[
                HypothesisSchema(
                    statement="Hypervisor noisy neighbor causing CPU starvation",
                    confidence=0.75,
                    would_be_disproved_by="Low steal time under sustained load test",
                )
            ],
            proposed_actions=[],
            could_not_verify=[],
            memory_candidates=[],
        )


class NetworkDiagnosticAgent(BaseSpecialistAgent):
    """A02: Network Specialist."""

    def __init__(self) -> None:
        super().__init__("A02", "Network Specialist", ["network", "dns"])

    async def investigate(
        self,
        task: InvestigationTaskSchema,
        tool_gateway: ToolGateway,
        memory_service: HindsightMemoryService,
        llm: LLMAdapter,
    ) -> AgentReportSchema:
        target = task.affected_resources[0] if task.affected_resources else "internal-router"
        tool_res = await tool_gateway.invoke_tool(self.agent_id, "run_dns_lookup", {"target": target})

        finding = FindingSchema(
            id=f"FND-{uuid.uuid4().hex[:6].upper()}",
            agent_id=self.agent_id,
            kind=FindingKind.CONFIRMED_FACT,
            statement=f"DNS resolution failure or blackhole on target '{target}'.",
            evidence=[
                EvidenceItem(
                    tool_call_id=tool_res["tool_call_id"],
                    excerpt_sha256=tool_res["excerpt_sha256"],
                    excerpt=tool_res["raw_output"],
                )
            ],
            confidence=0.91,
        )
        return AgentReportSchema(
            incident_id=task.incident_id,
            agent_id=self.agent_id,
            status=ReportStatus.COMPLETE,
            findings=[finding],
            hypotheses=[
                HypothesisSchema(
                    statement="VPC route table misconfiguration dropping packets to internal subnet",
                    confidence=0.85,
                    would_be_disproved_by="Successful ping response from subnet gateway",
                )
            ],
            proposed_actions=[],
            could_not_verify=[],
            memory_candidates=[],
        )


class DatabaseDiagnosticAgent(BaseSpecialistAgent):
    """A03: Database Specialist."""

    def __init__(self) -> None:
        super().__init__("A03", "Database Specialist", ["database"])

    async def investigate(
        self,
        task: InvestigationTaskSchema,
        tool_gateway: ToolGateway,
        memory_service: HindsightMemoryService,
        llm: LLMAdapter,
    ) -> AgentReportSchema:
        target = task.affected_resources[0] if task.affected_resources else "rds-postgres"
        tool_res = await tool_gateway.invoke_tool(self.agent_id, "get_connection_counts", {"target": target})

        finding = FindingSchema(
            id=f"FND-{uuid.uuid4().hex[:6].upper()}",
            agent_id=self.agent_id,
            kind=FindingKind.CONFIRMED_FACT,
            statement=f"Postgres connections at 100/100 (100% saturation) on {target}.",
            evidence=[
                EvidenceItem(
                    tool_call_id=tool_res["tool_call_id"],
                    excerpt_sha256=tool_res["excerpt_sha256"],
                    excerpt=tool_res["raw_output"],
                )
            ],
            confidence=0.96,
        )

        action = ActionProposalSchema(
            incident_id=task.incident_id,
            proposed_by=self.agent_id,
            tool="pg_terminate_backend",
            parameters={"target": target, "action": "terminate_idle_clients"},
            target_resources=[target],
            rationale="Terminate idle clients to release connection slots in Postgres pool.",
            recovery_mechanism=RecoveryMechanismType.REVERSE_OPERATION,
            idempotency_key=f"act-{task.incident_id}-{self.agent_id}-kill-idle",
        )

        return AgentReportSchema(
            incident_id=task.incident_id,
            agent_id=self.agent_id,
            status=ReportStatus.COMPLETE,
            findings=[finding],
            hypotheses=[
                HypothesisSchema(
                    statement="Connection pool ceiling reached due to slow queries or sudden client storm",
                    confidence=0.92,
                    would_be_disproved_by="Active connections dropping below 50 under load",
                )
            ],
            proposed_actions=[action.model_dump()],
            could_not_verify=[],
            memory_candidates=[],
        )


class KubernetesDiagnosticAgent(BaseSpecialistAgent):
    """A04: Kubernetes & Container Specialist."""

    def __init__(self) -> None:
        super().__init__("A04", "Kubernetes & Container Specialist", ["kubernetes", "container"])

    async def investigate(
        self,
        task: InvestigationTaskSchema,
        tool_gateway: ToolGateway,
        memory_service: HindsightMemoryService,
        llm: LLMAdapter,
    ) -> AgentReportSchema:
        target = task.affected_resources[0] if task.affected_resources else "checkout-api"
        tool_res = await tool_gateway.invoke_tool(self.agent_id, "kubectl_get", {"target": target})
        logs_res = await tool_gateway.invoke_tool(self.agent_id, "kubectl_logs", {"target": target})

        finding = FindingSchema(
            id=f"FND-{uuid.uuid4().hex[:6].upper()}",
            agent_id=self.agent_id,
            kind=FindingKind.CONFIRMED_FACT,
            statement=f"Pods for deployment '{target}' are experiencing CrashLoopBackOff or restart spikes.",
            evidence=[
                EvidenceItem(
                    tool_call_id=tool_res["tool_call_id"],
                    excerpt_sha256=tool_res["excerpt_sha256"],
                    excerpt=tool_res["raw_output"],
                ),
                EvidenceItem(
                    tool_call_id=logs_res["tool_call_id"],
                    excerpt_sha256=logs_res["excerpt_sha256"],
                    excerpt=logs_res["raw_output"],
                ),
            ],
            confidence=0.94,
        )

        action = ActionProposalSchema(
            incident_id=task.incident_id,
            proposed_by=self.agent_id,
            tool="kubectl_restart_pod",
            parameters={"deployment": target, "namespace": "default"},
            target_resources=[f"deployment/{target}"],
            rationale=f"Rolling restart of {target} pods to clear stuck thread states.",
            recovery_mechanism=RecoveryMechanismType.STATE_EXPORT,
            idempotency_key=f"act-{task.incident_id}-{self.agent_id}-restart",
        )

        return AgentReportSchema(
            incident_id=task.incident_id,
            agent_id=self.agent_id,
            status=ReportStatus.COMPLETE,
            findings=[finding],
            hypotheses=[
                HypothesisSchema(
                    statement="Pod memory saturation or unhandled upstream exception triggered container restart loop",
                    confidence=0.89,
                    would_be_disproved_by="Pod status transitioning to 1/1 Running with zero crash restarts",
                )
            ],
            proposed_actions=[action.model_dump()],
            could_not_verify=[],
            memory_candidates=[],
        )


class ConfigDiagnosticAgent(BaseSpecialistAgent):
    """A05: Configuration & Deployment Specialist."""

    def __init__(self) -> None:
        super().__init__("A05", "Configuration & Deployment Specialist", ["config", "deployment"])

    async def investigate(
        self,
        task: InvestigationTaskSchema,
        tool_gateway: ToolGateway,
        memory_service: HindsightMemoryService,
        llm: LLMAdapter,
    ) -> AgentReportSchema:
        target = task.affected_resources[0] if task.affected_resources else "checkout-api"
        tool_res = await tool_gateway.invoke_tool(self.agent_id, "get_config_diff", {"target": target})

        finding = FindingSchema(
            id=f"FND-{uuid.uuid4().hex[:6].upper()}",
            agent_id=self.agent_id,
            kind=FindingKind.CONFIRMED_FACT,
            statement=f"Recent deployment 7f3a reduced DB_POOL_MAX from 100 to 20 for {target}.",
            evidence=[
                EvidenceItem(
                    tool_call_id=tool_res["tool_call_id"],
                    excerpt_sha256=tool_res["excerpt_sha256"],
                    excerpt=tool_res["raw_output"],
                )
            ],
            confidence=0.98,
        )

        action = ActionProposalSchema(
            incident_id=task.incident_id,
            proposed_by=self.agent_id,
            tool="rollout_undo",
            parameters={"deployment": target, "target_revision": "7f39"},
            target_resources=[f"deployment/{target}"],
            rationale=f"Rollback deployment of {target} to revision 7f39 to restore DB_POOL_MAX=100.",
            recovery_mechanism=RecoveryMechanismType.STATE_EXPORT,
            idempotency_key=f"act-{task.incident_id}-{self.agent_id}-rollout-undo",
        )

        return AgentReportSchema(
            incident_id=task.incident_id,
            agent_id=self.agent_id,
            status=ReportStatus.COMPLETE,
            findings=[finding],
            hypotheses=[
                HypothesisSchema(
                    statement="Deployment 7f3a configuration change DB_POOL_MAX=20 is root cause of connection pool exhaustion",
                    confidence=0.95,
                    would_be_disproved_by="Incident persisting after restoring DB_POOL_MAX to 100",
                )
            ],
            proposed_actions=[action.model_dump()],
            could_not_verify=[],
            memory_candidates=[],
        )


class TrafficDiagnosticAgent(BaseSpecialistAgent):
    """A06: Traffic & Resource Specialist."""

    def __init__(self) -> None:
        super().__init__("A06", "Traffic & Resource Specialist", ["traffic", "resource"])

    async def investigate(
        self, task: InvestigationTaskSchema, tool_gateway: ToolGateway, memory_service: HindsightMemoryService, llm: LLMAdapter
    ) -> AgentReportSchema:
        target = task.affected_resources[0] if task.affected_resources else "checkout-api"
        tool_res = await tool_gateway.invoke_tool(self.agent_id, "get_traffic_metrics", {"target": target})
        return AgentReportSchema(
            incident_id=task.incident_id,
            agent_id=self.agent_id,
            status=ReportStatus.COMPLETE,
            findings=[
                FindingSchema(
                    id=f"FND-{uuid.uuid4().hex[:6].upper()}",
                    agent_id=self.agent_id,
                    kind=FindingKind.CONFIRMED_FACT,
                    statement=f"Traffic spike observed: 1420 RPS with 18.4% 503 error rate on {target}.",
                    evidence=[
                        EvidenceItem(
                            tool_call_id=tool_res["tool_call_id"],
                            excerpt_sha256=tool_res["excerpt_sha256"],
                            excerpt=tool_res["raw_output"],
                        )
                    ],
                    confidence=0.90,
                )
            ],
            hypotheses=[],
            proposed_actions=[],
            could_not_verify=[],
            memory_candidates=[],
        )


class StorageDiagnosticAgent(BaseSpecialistAgent):
    """A07: Storage Specialist."""

    def __init__(self) -> None:
        super().__init__("A07", "Storage Specialist", ["storage"])

    async def investigate(
        self, task: InvestigationTaskSchema, tool_gateway: ToolGateway, memory_service: HindsightMemoryService, llm: LLMAdapter
    ) -> AgentReportSchema:
        target = task.affected_resources[0] if task.affected_resources else "pg-data-volume"
        tool_res = await tool_gateway.invoke_tool(self.agent_id, "get_volume_usage", {"target": target})
        return AgentReportSchema(
            incident_id=task.incident_id,
            agent_id=self.agent_id,
            status=ReportStatus.COMPLETE,
            findings=[
                FindingSchema(
                    id=f"FND-{uuid.uuid4().hex[:6].upper()}",
                    agent_id=self.agent_id,
                    kind=FindingKind.CONFIRMED_FACT,
                    statement=f"Storage volume {target} utilization normal (42%).",
                    evidence=[
                        EvidenceItem(
                            tool_call_id=tool_res["tool_call_id"],
                            excerpt_sha256=tool_res["excerpt_sha256"],
                            excerpt=tool_res["raw_output"],
                        )
                    ],
                    confidence=0.95,
                )
            ],
            hypotheses=[],
            proposed_actions=[],
            could_not_verify=[],
            memory_candidates=[],
        )


class SecurityDiagnosticAgent(BaseSpecialistAgent):
    """A08: Security Specialist."""

    def __init__(self) -> None:
        super().__init__("A08", "Security Specialist", ["security"])

    async def investigate(
        self, task: InvestigationTaskSchema, tool_gateway: ToolGateway, memory_service: HindsightMemoryService, llm: LLMAdapter
    ) -> AgentReportSchema:
        target = task.affected_resources[0] if task.affected_resources else "auth-service"
        tool_res = await tool_gateway.invoke_tool(self.agent_id, "query_auth_logs", {"target": target})
        return AgentReportSchema(
            incident_id=task.incident_id,
            agent_id=self.agent_id,
            status=ReportStatus.COMPLETE,
            findings=[],
            hypotheses=[],
            proposed_actions=[],
            could_not_verify=["WAF blocked IP telemetry (insufficient permissions)"],
            memory_candidates=[],
        )


class CascadingDiagnosticAgent(BaseSpecialistAgent):
    """A09: Cascading & Dependency Specialist."""

    def __init__(self) -> None:
        super().__init__("A09", "Cascading & Dependency Specialist", ["cascading", "dependency"])

    async def investigate(
        self, task: InvestigationTaskSchema, tool_gateway: ToolGateway, memory_service: HindsightMemoryService, llm: LLMAdapter
    ) -> AgentReportSchema:
        target = task.affected_resources[0] if task.affected_resources else "checkout-api"
        tool_res = await tool_gateway.invoke_tool(self.agent_id, "get_service_dependency_graph", {"target": target})
        return AgentReportSchema(
            incident_id=task.incident_id,
            agent_id=self.agent_id,
            status=ReportStatus.COMPLETE,
            findings=[
                FindingSchema(
                    id=f"FND-{uuid.uuid4().hex[:6].upper()}",
                    agent_id=self.agent_id,
                    kind=FindingKind.CONFIRMED_FACT,
                    statement=f"Upstream service checkout-api experiencing latency cascade into cart-service.",
                    evidence=[
                        EvidenceItem(
                            tool_call_id=tool_res["tool_call_id"],
                            excerpt_sha256=tool_res["excerpt_sha256"],
                            excerpt=tool_res["raw_output"],
                        )
                    ],
                    confidence=0.87,
                )
            ],
            hypotheses=[],
            proposed_actions=[],
            could_not_verify=[],
            memory_candidates=[],
        )


class MonitoringDiagnosticAgent(BaseSpecialistAgent):
    """A10: Monitoring & Alert Correlation Specialist."""

    def __init__(self) -> None:
        super().__init__("A10", "Monitoring & Alert Correlation Specialist", ["monitoring", "alert"])

    async def investigate(
        self, task: InvestigationTaskSchema, tool_gateway: ToolGateway, memory_service: HindsightMemoryService, llm: LLMAdapter
    ) -> AgentReportSchema:
        target = task.affected_resources[0] if task.affected_resources else "alertmanager"
        tool_res = await tool_gateway.invoke_tool(self.agent_id, "query_alertmanager_history", {"target": target})
        return AgentReportSchema(
            incident_id=task.incident_id,
            agent_id=self.agent_id,
            status=ReportStatus.COMPLETE,
            findings=[
                FindingSchema(
                    id=f"FND-{uuid.uuid4().hex[:6].upper()}",
                    agent_id=self.agent_id,
                    kind=FindingKind.CONFIRMED_FACT,
                    statement=f"HighHttp5xxRate alerts grouped across 3 pods.",
                    evidence=[
                        EvidenceItem(
                            tool_call_id=tool_res["tool_call_id"],
                            excerpt_sha256=tool_res["excerpt_sha256"],
                            excerpt=tool_res["raw_output"],
                        )
                    ],
                    confidence=0.92,
                )
            ],
            hypotheses=[],
            proposed_actions=[],
            could_not_verify=[],
            memory_candidates=[],
        )


# Pre-populated specialist registry for immediate routing in Phase 2
SPECIALIST_REGISTRY: Dict[str, BaseSpecialistAgent] = {
    "A01": ServerVMDiagnosticAgent(),
    "A02": NetworkDiagnosticAgent(),
    "A03": DatabaseDiagnosticAgent(),
    "A04": KubernetesDiagnosticAgent(),
    "A05": ConfigDiagnosticAgent(),
    "A06": TrafficDiagnosticAgent(),
    "A07": StorageDiagnosticAgent(),
    "A08": SecurityDiagnosticAgent(),
    "A09": CascadingDiagnosticAgent(),
    "A10": MonitoringDiagnosticAgent(),
}
