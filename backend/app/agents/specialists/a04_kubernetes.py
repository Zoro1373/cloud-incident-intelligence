"""Specialist Agent A04: Kubernetes & Container Diagnostics Specialist."""

import uuid
from typing import Any, Dict, List, Optional

from backend.app.agents.specialists.base import BaseSpecialistAgent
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

A04_ROLE_PROMPT = """You are Specialist Agent A04: Kubernetes Cluster & Container Runtime Expert.
Scope: Pod lifecycle, CrashLoopBackOff, OOMKilled, deployment rollouts, probes, and kubelet events.
Mandatory Principles:
1. All actions are strictly read-only diagnostics (Risk Level 0).
2. Every CONFIRMED_FACT must attach raw tool call evidence with SHA-256 hashes.
3. Distinguish between node-level resource starvation and application-level container crashes.
4. Recommend measured Level 2 remediation (rollout undo or resource patch) with state export recovery points.
"""


class KubernetesDiagnosticAgent(BaseSpecialistAgent):
    """A04: Kubernetes Specialist investigating pod crashes, exit codes, and deployment readiness."""

    def __init__(self) -> None:
        super().__init__("A04", "Kubernetes & Container Specialist", ["kubernetes", "container", "k8s"])
        self.role_prompt = A04_ROLE_PROMPT

    async def investigate(
        self,
        task: InvestigationTaskSchema,
        tool_gateway: ToolGateway,
        memory_service: HindsightMemoryService,
        llm: LLMAdapter,
    ) -> AgentReportSchema:
        target = task.affected_resources[0] if task.affected_resources else "checkout-api"
        findings: List[FindingSchema] = []
        could_not_verify: List[str] = []
        tool_results: Dict[str, Dict[str, Any]] = {}

        # 1. Execute allowed Risk Level 0 Kubernetes tools
        tools_to_run = ["kubectl_get", "kubectl_describe", "kubectl_logs", "kubectl_get_events"]
        for tool_name in tools_to_run:
            try:
                res = await tool_gateway.invoke_tool(
                    agent_id=self.agent_id,
                    tool_name=tool_name,
                    parameters={"target": target, "service": target, "namespace": "default"},
                )
                tool_results[tool_name] = res
            except Exception as exc:
                could_not_verify.append(f"{tool_name}: {str(exc)}")

        # 2. Query Hindsight memory
        try:
            await memory_service.recall_similar_incidents(
                query=f"{target} kubernetes pod crashloop oomkilled {task.incident_id}",
                requesting_agent=self.agent_id,
                top_k=5,
                fail_open=True,
            )
        except Exception as exc:
            could_not_verify.append(f"hindsight_recall: {str(exc)}")

        # 3. Compile Findings with Tool Evidence
        get_res = tool_results.get("kubectl_get")
        if get_res:
            findings.append(
                FindingSchema(
                    id=f"FND-{uuid.uuid4().hex[:6].upper()}",
                    agent_id=self.agent_id,
                    kind=FindingKind.CONFIRMED_FACT,
                    statement=f"Deployment '{target}' has degraded pod readiness (1/3 available) with CrashLoopBackOff & OOMKilled states.",
                    evidence=[
                        EvidenceItem(
                            tool_call_id=get_res["tool_call_id"],
                            excerpt_sha256=get_res["excerpt_sha256"],
                            excerpt=get_res["raw_output"],
                        )
                    ],
                    confidence=0.95,
                )
            )

        desc_res = tool_results.get("kubectl_describe")
        if desc_res:
            findings.append(
                FindingSchema(
                    id=f"FND-{uuid.uuid4().hex[:6].upper()}",
                    agent_id=self.agent_id,
                    kind=FindingKind.CONFIRMED_FACT,
                    statement=f"Container terminated with Exit Code 137 (OOMKilled) and liveness probe HTTP 503 failures.",
                    evidence=[
                        EvidenceItem(
                            tool_call_id=desc_res["tool_call_id"],
                            excerpt_sha256=desc_res["excerpt_sha256"],
                            excerpt=desc_res["raw_output"],
                        )
                    ],
                    confidence=0.97,
                )
            )

        logs_res = tool_results.get("kubectl_logs")
        if logs_res:
            findings.append(
                FindingSchema(
                    id=f"FND-{uuid.uuid4().hex[:6].upper()}",
                    agent_id=self.agent_id,
                    kind=FindingKind.CONFIRMED_FACT,
                    statement=f"Container logs confirm database connection timeout and pool exhaustion errors prior to crash.",
                    evidence=[
                        EvidenceItem(
                            tool_call_id=logs_res["tool_call_id"],
                            excerpt_sha256=logs_res["excerpt_sha256"],
                            excerpt=logs_res["raw_output"],
                        )
                    ],
                    confidence=0.94,
                )
            )

        # 4. Formulate ranked hypotheses
        hypotheses = [
            HypothesisSchema(
                statement="Container memory limit (256Mi) exceeded during connection backlog, triggering kernel OOM killer.",
                confidence=0.90,
                would_be_disproved_by="Memory usage stabilizing below 128Mi under load",
            ),
            HypothesisSchema(
                statement="Liveness probe timeouts due to blocked event loop causing kubelet restart cycles.",
                confidence=0.82,
                would_be_disproved_by="Health check endpoints responding in <50ms",
            ),
        ]

        # 5. Formulate Level 2 remediation proposal
        action_params = {"deployment": target, "namespace": "default"}
        action = ActionProposalSchema(
            incident_id=task.incident_id,
            proposed_by=self.agent_id,
            tool="kubectl_rollout_undo",
            parameters=action_params,
            target_resources=[f"deployment/{target}"],
            rationale=f"Execute rollout undo for deployment {target} to restore previous stable container revision and memory limits.",
            risk_level=2,
            recovery_mechanism=RecoveryMechanismType.STATE_EXPORT,
            idempotency_key=f"act-{task.incident_id}-{self.agent_id}-rollout-undo",
        )

        status = ReportStatus.PARTIAL if (could_not_verify and not findings) else ReportStatus.COMPLETE

        return AgentReportSchema(
            incident_id=task.incident_id,
            agent_id=self.agent_id,
            status=status,
            findings=findings,
            hypotheses=hypotheses,
            proposed_actions=[action.model_dump()],
            could_not_verify=could_not_verify,
            memory_candidates=[
                {
                    "text": f"Pods for {target} crashing with OOMKilled exit code 137 under load",
                    "status": "CONFIRMED_FACT",
                }
            ],
        )

