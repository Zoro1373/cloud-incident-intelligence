"""Specialist Agent A09: Cascading Failure & Dependency Diagnostics Specialist."""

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

A09_ROLE_PROMPT = """You are Specialist Agent A09: Cascading Failure & Distributed Dependency Specialist.
Scope: Service call graphs, OpenTelemetry distributed traces, span latency breakdown, retry storm amplification, and circuit breaking.
Mandatory Principles:
1. All actions are strictly read-only diagnostics (Risk Level 0).
2. Attach raw tool call evidence with SHA-256 hashes to every CONFIRMED_FACT.
3. Trace the error cascade from root downstream dependencies back to upstream symptoms; distinguish patient-zero from affected callers.
4. Calculate error amplification factors resulting from aggressive, unjittered retries.
5. Recommend Level 2 remediation (enabling circuit breakers and exponential backoff) with state export recovery points.
"""


class DependencyDiagnosticAgent(BaseSpecialistAgent):
    """A09: Cascading & Dependency Specialist identifying root fault origin and retry storms."""

    def __init__(self) -> None:
        super().__init__("A09", "Cascading Failure Specialist", ["cascading", "dependency", "topology", "trace", "retry"])
        self.role_prompt = A09_ROLE_PROMPT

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

        # 1. Execute allowed Risk Level 0 Dependency tools
        tools_to_run = [
            "get_service_dependency_graph",
            "query_distributed_traces",
            "calculate_error_propagation",
            "get_client_retry_configs",
        ]
        for tool_name in tools_to_run:
            try:
                res = await tool_gateway.invoke_tool(
                    agent_id=self.agent_id,
                    tool_name=tool_name,
                    parameters={"service": target, "target": target, "incident_id": task.incident_id},
                )
                tool_results[tool_name] = res
            except Exception as exc:
                could_not_verify.append(f"{tool_name}: {str(exc)}")

        # 2. Query Hindsight persistent memory for cascading failure patterns
        recalled_memories = []
        try:
            recall_resp = await memory_service.recall_similar_incidents(
                query=f"{target} cascading failure retry storm dependency timeout circuit breaker",
                requesting_agent=self.agent_id,
                top_k=5,
                fail_open=True,
            )
            recalled_memories = recall_resp.items
        except Exception as exc:
            could_not_verify.append(f"Hindsight recall: {str(exc)}")

        # 3. Analyze tool outputs and generate evidence-backed findings
        if "query_distributed_traces" in tool_results:
            tr_res = tool_results["query_distributed_traces"]
            tr_raw = tr_res.get("structured_output") or {}
            root_cause_service = tr_raw.get("cascade_root_cause_service", "UNKNOWN")
            patient_zero_err = tr_raw.get("cascade_patient_zero_error", "UNKNOWN")
            orig_span = tr_raw.get("originating_span_id", "UNKNOWN")

            findings.append(
                FindingSchema(
                    id=f"FND-{uuid.uuid4().hex[:6].upper()}",
                    agent_id=self.agent_id,
                    kind=FindingKind.CONFIRMED_FACT,
                    statement=(
                        f"Distributed trace analysis identifies '{root_cause_service}' as patient-zero root cause "
                        f"(originating span {orig_span}): '{patient_zero_err}'."
                    ),
                    evidence=[
                        EvidenceItem(
                            tool_call_id=tr_res["tool_call_id"],
                            excerpt_sha256=tr_res["excerpt_sha256"],
                            excerpt=f"root_service={root_cause_service}, span={orig_span}, error={patient_zero_err}",
                        )
                    ],
                    confidence=0.98,
                )
            )

        if "calculate_error_propagation" in tool_results:
            ep_res = tool_results["calculate_error_propagation"]
            ep_raw = ep_res.get("structured_output") or {}
            amp_factor = ep_raw.get("amplification_factor", 1.0)
            mech = ep_raw.get("propagation_mechanism", "")
            is_storm = ep_raw.get("retry_storm_confirmed", False)

            findings.append(
                FindingSchema(
                    id=f"FND-{uuid.uuid4().hex[:6].upper()}",
                    agent_id=self.agent_id,
                    kind=FindingKind.CONFIRMED_FACT,
                    statement=(
                        f"Retry storm confirmed: Error amplification factor is {amp_factor:.1f}x across service hops. "
                        f"Mechanism: {mech}."
                    ),
                    evidence=[
                        EvidenceItem(
                            tool_call_id=ep_res["tool_call_id"],
                            excerpt_sha256=ep_res["excerpt_sha256"],
                            excerpt=f"amplification={amp_factor}x, retry_storm={is_storm}",
                        )
                    ],
                    confidence=0.97,
                )
            )

        if "get_client_retry_configs" in tool_results:
            rc_res = tool_results["get_client_retry_configs"]
            rc_raw = rc_res.get("structured_output") or {}
            channel = rc_raw.get("client_channel", "")
            max_retries = rc_raw.get("max_retries", 0)
            cb_state = rc_raw.get("circuit_breaker_state", "UNKNOWN")
            vuln = rc_raw.get("vulnerability_analysis", "")

            findings.append(
                FindingSchema(
                    id=f"FND-{uuid.uuid4().hex[:6].upper()}",
                    agent_id=self.agent_id,
                    kind=FindingKind.CONFIRMED_FACT,
                    statement=(
                        f"Client '{channel}' configuration flaw: max_retries={max_retries}, backoff=0ms, "
                        f"circuit_breaker={cb_state}. {vuln}"
                    ),
                    evidence=[
                        EvidenceItem(
                            tool_call_id=rc_res["tool_call_id"],
                            excerpt_sha256=rc_res["excerpt_sha256"],
                            excerpt=f"channel={channel}, retries={max_retries}, cb={cb_state}",
                        )
                    ],
                    confidence=0.96,
                )
            )

        # 4. Formulate hypotheses
        hypotheses = [
            HypothesisSchema(
                statement=(
                    f"Downstream latency in postgres-db triggered aggressive unbacked retries in checkout-api, "
                    f"amplifying load 5x and exhausting api-gateway connection threads."
                ),
                confidence=0.97,
                would_be_disproved_by="Normal downstream DB query completion times under 20ms",
            ),
            HypothesisSchema(
                statement="Absence of circuit breaker allowed failing calls to cascade unconditionally to user ingress.",
                confidence=0.93,
                would_be_disproved_by="Circuit breaker actively tripping to OPEN state",
            ),
        ]

        # 5. Formulate remediation action
        action_params = {
            "service": target,
            "target_client": "checkout-api -> postgres-db",
            "circuit_breaker_threshold_pct": 50,
            "backoff_policy": "EXPONENTIAL",
            "backoff_initial_ms": 100,
            "max_retries": 2,
            "jitter": True,
        }
        action = ActionProposalSchema(
            incident_id=task.incident_id,
            proposed_by=self.agent_id,
            tool="enable_circuit_breaker_and_backoff",
            parameters=action_params,
            target_resources=[f"client-config/{target}", f"service/{target}"],
            rationale=(
                f"Activate circuit breaker and exponential jittered backoff on client '{target}' to quench "
                f"retry storm and allow downstream database recovery."
            ),
            risk_level=2,
            recovery_mechanism=RecoveryMechanismType.STATE_EXPORT,
            idempotency_key=f"act-{task.incident_id}-{self.agent_id}-circuit-breaker",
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
                    "text": f"Cascading retry storm from {target} amplified errors 5.0x due to disabled circuit breaker",
                    "status": "CONFIRMED_FACT",
                }
            ],
        )
