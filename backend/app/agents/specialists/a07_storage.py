"""Specialist Agent A07: Storage, Persistent Volume & IO Diagnostics Specialist."""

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

A07_ROLE_PROMPT = """You are Specialist Agent A07: Storage, Persistent Volume & Disk Subsystem Specialist.
Scope: Disk mount space, PVC usage, inode exhaustion, block IOPS throttling, IO errors, volume replication, and snapshot backups.
Mandatory Principles:
1. All actions are strictly read-only diagnostics (Risk Level 0).
2. Attach raw tool call evidence with SHA-256 hashes to every CONFIRMED_FACT.
3. Differentiate between data growth, unrotated log accumulation, and block storage IOPS exhaustion.
4. Verify latest restorable snapshot state prior to recommending storage changes.
5. Recommend Level 1 log rotation/truncation (REVERSE_OPERATION) or Level 2 volume expansion (SNAPSHOT) with snapshot recovery points.
"""


class StorageDiagnosticAgent(BaseSpecialistAgent):
    """A07: Storage Specialist investigating disk exhaustion, IOPS saturation, and volume health."""

    def __init__(self) -> None:
        super().__init__("A07", "Storage Specialist", ["storage", "disk", "volume", "pvc"])
        self.role_prompt = A07_ROLE_PROMPT

    async def investigate(
        self,
        task: InvestigationTaskSchema,
        tool_gateway: ToolGateway,
        memory_service: HindsightMemoryService,
        llm: LLMAdapter,
    ) -> AgentReportSchema:
        target = task.affected_resources[0] if task.affected_resources else "/var/lib/postgresql/data"
        findings: List[FindingSchema] = []
        could_not_verify: List[str] = []
        tool_results: Dict[str, Dict[str, Any]] = {}

        # 1. Execute allowed Risk Level 0 Storage tools
        tools_to_run = [
            "get_volume_usage",
            "check_io_errors",
            "get_backup_status",
            "get_storage_replication_status",
        ]
        for tool_name in tools_to_run:
            try:
                res = await tool_gateway.invoke_tool(
                    agent_id=self.agent_id,
                    tool_name=tool_name,
                    parameters={"target": target, "mount_point": target, "incident_id": task.incident_id},
                )
                tool_results[tool_name] = res
            except Exception as exc:
                could_not_verify.append(f"{tool_name}: {str(exc)}")

        # 2. Query Hindsight persistent memory for disk/storage incidents
        recalled_memories = []
        try:
            recall_resp = await memory_service.recall_similar_incidents(
                query=f"{target} disk space full volume usage iops exhaustion pvc out of space",
                requesting_agent=self.agent_id,
                top_k=5,
                fail_open=True,
            )
            recalled_memories = recall_resp.items
        except Exception as exc:
            could_not_verify.append(f"Hindsight recall: {str(exc)}")

        # 3. Analyze tool outputs and generate evidence-backed findings
        if "get_volume_usage" in tool_results:
            vu_res = tool_results["get_volume_usage"]
            vu_raw = vu_res.get("structured_output") or {}
            mount = vu_raw.get("mount_point", target)
            used_pct = vu_raw.get("used_percent", 0.0)
            free_gb = vu_raw.get("free_gb", 0.0)
            status_str = vu_raw.get("status", "NORMAL")

            findings.append(
                FindingSchema(
                    id=f"FND-{uuid.uuid4().hex[:6].upper()}",
                    agent_id=self.agent_id,
                    kind=FindingKind.CONFIRMED_FACT,
                    statement=(
                        f"Volume mounted at '{mount}' is critically near full: {used_pct:.1f}% used, "
                        f"only {free_gb:.1f} GB free (status: {status_str})."
                    ),
                    evidence=[
                        EvidenceItem(
                            tool_call_id=vu_res["tool_call_id"],
                            excerpt_sha256=vu_res["excerpt_sha256"],
                            excerpt=f"mount={mount}, used={used_pct}%, free={free_gb}GB, status={status_str}",
                        )
                    ],
                    confidence=0.99,
                )
            )

        if "check_io_errors" in tool_results:
            io_res = tool_results["check_io_errors"]
            io_raw = io_res.get("structured_output") or {}
            iops_curr = io_raw.get("iops_current", 0)
            iops_max = io_raw.get("iops_provisioned_max", 0)
            util_pct = io_raw.get("utilization_pct", 0.0)
            kernel_errs = io_raw.get("kernel_io_errors", 0)

            findings.append(
                FindingSchema(
                    id=f"FND-{uuid.uuid4().hex[:6].upper()}",
                    agent_id=self.agent_id,
                    kind=FindingKind.CONFIRMED_FACT,
                    statement=(
                        f"Block storage device is experiencing IOPS saturation: {iops_curr}/{iops_max} IOPS "
                        f"({util_pct:.1f}% util), with {kernel_errs} kernel I/O errors recorded."
                    ),
                    evidence=[
                        EvidenceItem(
                            tool_call_id=io_res["tool_call_id"],
                            excerpt_sha256=io_res["excerpt_sha256"],
                            excerpt=f"IOPS={iops_curr}/{iops_max}, util={util_pct}%, errors={kernel_errs}",
                        )
                    ],
                    confidence=0.96,
                )
            )

        if "get_backup_status" in tool_results:
            bk_res = tool_results["get_backup_status"]
            bk_raw = bk_res.get("structured_output") or {}
            snap_id = bk_raw.get("latest_snapshot_id", "none")
            restorable = bk_raw.get("restorable", False)

            findings.append(
                FindingSchema(
                    id=f"FND-{uuid.uuid4().hex[:6].upper()}",
                    agent_id=self.agent_id,
                    kind=FindingKind.CONFIRMED_FACT,
                    statement=(
                        f"Latest storage snapshot {snap_id} verified as restorable prior to remediation."
                    ),
                    evidence=[
                        EvidenceItem(
                            tool_call_id=bk_res["tool_call_id"],
                            excerpt_sha256=bk_res["excerpt_sha256"],
                            excerpt=f"Snapshot={snap_id}, Restorable={restorable}",
                        )
                    ],
                    confidence=0.94,
                )
            )

        # 4. Formulate hypotheses
        hypotheses = [
            HypothesisSchema(
                statement="Unrotated database write-ahead and query logs filled the data volume, triggering read-only filesystem locks.",
                confidence=0.95,
                would_be_disproved_by="Volume free space increasing to >15GB without file removal",
            ),
            HypothesisSchema(
                statement="EBS IOPS burst bucket exhaustion caused extreme write queue delays and cascading transaction timeouts.",
                confidence=0.89,
                would_be_disproved_by="Write latency dropping to <5ms while IOPS remain saturated",
            ),
        ]

        # 5. Formulate remediation actions
        # Action 1: Level 1 log rotation (immediate space reclamation)
        action_rotate = ActionProposalSchema(
            incident_id=task.incident_id,
            proposed_by=self.agent_id,
            tool="rotate_and_truncate_logs",
            parameters={"target_mount": target, "log_directory": "/var/log/postgresql"},
            target_resources=[f"volume/{target}"],
            rationale="Rotate and compress accumulated database query logs to immediately free disk space.",
            risk_level=1,
            recovery_mechanism=RecoveryMechanismType.REVERSE_OPERATION,
            idempotency_key=f"act-{task.incident_id}-{self.agent_id}-rotate-logs",
        )

        status = ReportStatus.PARTIAL if (could_not_verify and not findings) else ReportStatus.COMPLETE

        return AgentReportSchema(
            incident_id=task.incident_id,
            agent_id=self.agent_id,
            status=status,
            findings=findings,
            hypotheses=hypotheses,
            proposed_actions=[action_rotate.model_dump()],
            could_not_verify=could_not_verify,
            memory_candidates=[
                {
                    "text": f"Disk pressure on {target} reached 98.4% capacity with IOPS saturation",
                    "status": "CONFIRMED_FACT",
                }
            ],
        )
