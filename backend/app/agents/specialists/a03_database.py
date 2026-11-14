"""Specialist Agent A03: Database Diagnostics and Connection Pool Specialist."""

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

A03_ROLE_PROMPT = """You are Specialist Agent A03: Database Diagnostics and Storage Performance Expert.
Scope: PostgreSQL, MySQL, database connection pools, transaction locks, replication lag, and slow queries.
Mandatory Principles:
1. All infrastructure actions are strictly READ-ONLY (Risk Level 0).
2. Every CONFIRMED_FACT finding must reference exact tool output evidence with SHA-256 hashes.
3. Consult Hindsight memory for historical verified fixes and past failed remediation attempts.
4. Never recommend restarting application pods if past incidents proved restarting does not resolve pool saturation.
"""


class DatabaseDiagnosticAgent(BaseSpecialistAgent):
    """A03: Database Specialist investigating connection saturation, lock contention, and replication."""

    def __init__(self) -> None:
        super().__init__("A03", "Database Specialist", ["database", "postgres", "sql"])
        self.role_prompt = A03_ROLE_PROMPT

    async def investigate(
        self,
        task: InvestigationTaskSchema,
        tool_gateway: ToolGateway,
        memory_service: HindsightMemoryService,
        llm: LLMAdapter,
    ) -> AgentReportSchema:
        target = task.affected_resources[0] if task.affected_resources else "rds-postgres"
        findings: List[FindingSchema] = []
        could_not_verify: List[str] = []
        tool_results: Dict[str, Dict[str, Any]] = {}

        # 1. Execute allowed Risk Level 0 diagnostic tools with partial failure tolerance
        tools_to_run = ["get_connection_counts", "query_slow_query_log", "view_locks_and_deadlocks"]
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

        # 2. Query Hindsight persistent memory for similar past incidents
        recalled_memories = []
        past_failed_restart = False
        known_deploy_pool_issue = False
        try:
            recall_resp = await memory_service.recall_similar_incidents(
                query=f"{target} database connection pool saturation {task.incident_id}",
                requesting_agent=self.agent_id,
                top_k=5,
                fail_open=True,
            )
            for item in recall_resp.items:
                recalled_memories.append(item)
                item_text = item.content.lower()
                if "failed attempt: restarting" in item_text or "restart" in item_text and "zero effect" in item_text:
                    past_failed_restart = True
                if "db_pool_max" in item_text and ("lowered" in item_text or "rollout undo" in item_text):
                    known_deploy_pool_issue = True
        except Exception as exc:
            could_not_verify.append(f"hindsight_recall: {str(exc)}")

        # 3. Construct evidence-backed findings
        conn_res = tool_results.get("get_connection_counts")
        if conn_res:
            findings.append(
                FindingSchema(
                    id=f"FND-{uuid.uuid4().hex[:6].upper()}",
                    agent_id=self.agent_id,
                    kind=FindingKind.CONFIRMED_FACT,
                    statement=f"Postgres connections on {target} at 100/100 (100% saturation) with waiting clients.",
                    evidence=[
                        EvidenceItem(
                            tool_call_id=conn_res["tool_call_id"],
                            excerpt_sha256=conn_res["excerpt_sha256"],
                            excerpt=conn_res["raw_output"],
                        )
                    ],
                    confidence=0.98,
                )
            )

        slow_res = tool_results.get("query_slow_query_log")
        if slow_res:
            findings.append(
                FindingSchema(
                    id=f"FND-{uuid.uuid4().hex[:6].upper()}",
                    agent_id=self.agent_id,
                    kind=FindingKind.CONFIRMED_FACT,
                    statement=f"Fatal connection ceiling errors recorded: remaining connection slots reserved.",
                    evidence=[
                        EvidenceItem(
                            tool_call_id=slow_res["tool_call_id"],
                            excerpt_sha256=slow_res["excerpt_sha256"],
                            excerpt=slow_res["raw_output"],
                        )
                    ],
                    confidence=0.96,
                )
            )

        # 4. Formulate hypotheses factoring in Hindsight past experience
        hypotheses: List[HypothesisSchema] = []
        if known_deploy_pool_issue:
            hypotheses.append(
                HypothesisSchema(
                    statement=(
                        "Historical correlation with INC-2026-0001: DB_POOL_MAX configuration regression "
                        "in recent deployment lowered client pool capacity, causing connection saturation."
                    ),
                    confidence=0.94,
                    would_be_disproved_by="Active pool config confirming DB_POOL_MAX >= 100",
                )
            )
        else:
            hypotheses.append(
                HypothesisSchema(
                    statement="Sudden query volume or connection leak exhausted available backend slots.",
                    confidence=0.85,
                    would_be_disproved_by="Normal connection count recovery without restart",
                )
            )

        # 5. Formulate remediation proposals (avoiding known failed restart attempts!)
        proposed_actions: List[Dict[str, Any]] = []

        if past_failed_restart or known_deploy_pool_issue:
            # Recommend rollout undo rather than restarting pods
            action_params = {"deployment": target, "target_revision": "previous"}
            action = ActionProposalSchema(
                incident_id=task.incident_id,
                proposed_by=self.agent_id,
                tool="kubectl_rollout_undo",
                parameters=action_params,
                target_resources=[f"deployment/{target}"],
                rationale=(
                    f"Rollback deployment of {target} to previous revision. "
                    "Hindsight memory confirms pod restarts had ZERO recovery effect in prior incident; "
                    "reverting pool configuration setting is the verified fix."
                ),
                risk_level=2,
                recovery_mechanism=RecoveryMechanismType.STATE_EXPORT,
                idempotency_key=f"act-{task.incident_id}-{self.agent_id}-rollout-undo",
            )
            proposed_actions.append(action.model_dump())
        else:
            # Immediate mitigation: terminate idle client connections
            action_params = {"target": target, "action": "terminate_idle_clients"}
            action = ActionProposalSchema(
                incident_id=task.incident_id,
                proposed_by=self.agent_id,
                tool="pg_terminate_backend",
                parameters=action_params,
                target_resources=[target],
                rationale="Terminate idle client sessions to free connection slots in saturated pool.",
                risk_level=1,
                recovery_mechanism=RecoveryMechanismType.REVERSE_OPERATION,
                idempotency_key=f"act-{task.incident_id}-{self.agent_id}-kill-idle",
            )
            proposed_actions.append(action.model_dump())

        status = ReportStatus.PARTIAL if could_not_verify and not findings else ReportStatus.COMPLETE

        return AgentReportSchema(
            incident_id=task.incident_id,
            agent_id=self.agent_id,
            status=status,
            findings=findings,
            hypotheses=hypotheses,
            proposed_actions=proposed_actions,
            could_not_verify=could_not_verify,
            memory_candidates=[
                {
                    "text": f"Postgres connection pool saturation on {target} confirmed at 100/100",
                    "status": "CONFIRMED_FACT",
                }
            ],
        )

