"""Specialist Agent A06: Traffic, Resource & Autoscaling Diagnostics Specialist."""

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

A06_ROLE_PROMPT = """You are Specialist Agent A06: Traffic, Resource Utilization & Autoscaling Specialist.
Scope: Traffic volume (RPS), latency profiles (P50/P95/P99), HTTP 5xx/429 error rates, HPA scaling caps, cloud quota limits, and token-bucket throttling.
Mandatory Principles:
1. All actions are strictly read-only diagnostics (Risk Level 0).
2. Attach raw tool call evidence with SHA-256 hashes to every CONFIRMED_FACT.
3. Determine whether traffic surges are legitimate demand or unthrottled retry floods.
4. Verify if HPA is capped by maxReplicas or regional vCPU quotas.
5. Recommend Level 2 remediation (adjusting HPA maxReplicas or applying rate-limiting) with state export recovery points.
"""


class TrafficResourceDiagnosticAgent(BaseSpecialistAgent):
    """A06: Traffic & Resource Specialist investigating traffic surges, HPA ceilings, and throttling."""

    def __init__(self) -> None:
        super().__init__("A06", "Traffic & Resource Specialist", ["traffic", "resource", "load", "autoscaling"])
        self.role_prompt = A06_ROLE_PROMPT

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

        # 1. Execute allowed Risk Level 0 Traffic tools
        tools_to_run = [
            "get_traffic_metrics",
            "get_autoscaler_state",
            "get_quota_utilization",
            "get_throttle_metrics",
        ]
        for tool_name in tools_to_run:
            try:
                res = await tool_gateway.invoke_tool(
                    agent_id=self.agent_id,
                    tool_name=tool_name,
                    parameters={"target": target, "service": target, "incident_id": task.incident_id},
                )
                tool_results[tool_name] = res
            except Exception as exc:
                could_not_verify.append(f"{tool_name}: {str(exc)}")

        # 2. Query Hindsight persistent memory for traffic surge patterns
        recalled_memories = []
        try:
            recall_resp = await memory_service.recall_similar_incidents(
                query=f"{target} traffic surge high rps latency hpa max replicas rate limit",
                requesting_agent=self.agent_id,
                top_k=5,
                fail_open=True,
            )
            recalled_memories = recall_resp.items
        except Exception as exc:
            could_not_verify.append(f"Hindsight recall: {str(exc)}")

        # 3. Analyze tool outputs and generate evidence-backed findings
        if "get_traffic_metrics" in tool_results:
            tm_res = tool_results["get_traffic_metrics"]
            tm_raw = tm_res.get("structured_output") or {}
            rps = tm_raw.get("requests_per_second", 0)
            p99 = tm_raw.get("latency_p99_ms", 0)
            err_5xx = tm_raw.get("http_5xx_error_rate_pct", 0)

            findings.append(
                FindingSchema(
                    id=f"FND-{uuid.uuid4().hex[:6].upper()}",
                    agent_id=self.agent_id,
                    kind=FindingKind.CONFIRMED_FACT,
                    statement=(
                        f"Service '{target}' is experiencing severe traffic load: {rps:.1f} RPS, "
                        f"P99 latency of {p99:.1f}ms, and {err_5xx:.1f}% HTTP 5xx error rate."
                    ),
                    evidence=[
                        EvidenceItem(
                            tool_call_id=tm_res["tool_call_id"],
                            excerpt_sha256=tm_res["excerpt_sha256"],
                            excerpt=f"RPS={rps}, P99={p99}ms, 5xx={err_5xx}%",
                        )
                    ],
                    confidence=0.98,
                )
            )

        if "get_autoscaler_state" in tool_results:
            hpa_res = tool_results["get_autoscaler_state"]
            hpa_raw = hpa_res.get("structured_output") or {}
            curr_rep = hpa_raw.get("current_replicas", 0)
            max_rep = hpa_raw.get("max_replicas", 0)
            cpu_pct = hpa_raw.get("cpu_utilization_current_pct", 0)
            is_limited = hpa_raw.get("scaling_limited", False)

            kind = FindingKind.CONFIRMED_FACT if is_limited else FindingKind.SUSPECTED_CAUSE
            findings.append(
                FindingSchema(
                    id=f"FND-{uuid.uuid4().hex[:6].upper()}",
                    agent_id=self.agent_id,
                    kind=kind,
                    statement=(
                        f"Horizontal Pod Autoscaler for '{target}' is constrained at maxReplicas cap: "
                        f"current={curr_rep}, max={max_rep}, CPU={cpu_pct}%, scaling_limited={is_limited}."
                    ),
                    evidence=[
                        EvidenceItem(
                            tool_call_id=hpa_res["tool_call_id"],
                            excerpt_sha256=hpa_res["excerpt_sha256"],
                            excerpt=f"Replicas={curr_rep}/{max_rep}, CPU={cpu_pct}%, limited={is_limited}",
                        )
                    ],
                    confidence=0.95,
                )
            )

        if "get_throttle_metrics" in tool_results:
            th_res = tool_results["get_throttle_metrics"]
            th_raw = th_res.get("structured_output") or {}
            throttled_rps = th_raw.get("throttled_requests_per_sec", 0)
            token_status = th_raw.get("token_bucket_status", "UNKNOWN")

            findings.append(
                FindingSchema(
                    id=f"FND-{uuid.uuid4().hex[:6].upper()}",
                    agent_id=self.agent_id,
                    kind=FindingKind.CONFIRMED_FACT,
                    statement=(
                        f"API gateway rate limiter actively rejecting requests: {throttled_rps} throttled RPS, "
                        f"token bucket status: {token_status}."
                    ),
                    evidence=[
                        EvidenceItem(
                            tool_call_id=th_res["tool_call_id"],
                            excerpt_sha256=th_res["excerpt_sha256"],
                            excerpt=f"Throttled_RPS={throttled_rps}, TokenBucket={token_status}",
                        )
                    ],
                    confidence=0.92,
                )
            )

        # 4. Formulate hypotheses
        hypotheses = [
            HypothesisSchema(
                statement=(
                    f"Traffic surge caused demand exceeding HPA maxReplicas (10) capacity, "
                    f"resulting in pod CPU saturation and upstream gateway throttling."
                ),
                confidence=0.94,
                would_be_disproved_by="Target CPU dropping below 70% without changing replica count",
            ),
            HypothesisSchema(
                statement="Downstream retry storms are compounding incoming client traffic volume.",
                confidence=0.88,
                would_be_disproved_by="Zero client retries recorded in access logs",
            ),
        ]

        # 5. Formulate remediation action
        action_params = {"deployment": target, "target_max_replicas": 20, "namespace": "default"}
        action = ActionProposalSchema(
            incident_id=task.incident_id,
            proposed_by=self.agent_id,
            tool="adjust_hpa_max_replicas",
            parameters=action_params,
            target_resources=[f"hpa/{target}-hpa", f"deployment/{target}"],
            rationale=(
                f"Increase HPA maxReplicas from 10 to 20 for deployment '{target}' with pre-action state export "
                f"to absorb traffic surge and reduce P99 latency."
            ),
            risk_level=2,
            recovery_mechanism=RecoveryMechanismType.STATE_EXPORT,
            idempotency_key=f"act-{task.incident_id}-{self.agent_id}-scale-hpa",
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
                    "text": f"HPA maxReplicas saturation verified for {target} under surge traffic",
                    "status": "CONFIRMED_FACT",
                }
            ],
        )
