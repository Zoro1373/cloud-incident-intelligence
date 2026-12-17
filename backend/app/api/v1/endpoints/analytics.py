"""SRE Analytics & Platform Telemetry REST Endpoints (Spec T-028)."""

from typing import Any, Dict, List
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import settings
from backend.app.core.security import AuthenticatedUser, UserRole, require_roles
from backend.app.db.models.action import ActionModel
from backend.app.db.models.incident import IncidentModel
from backend.app.db.models.memory_sync import MemorySyncModel
from backend.app.db.models.recovery import RecoveryPointModel
from backend.app.db.models.report import AgentReportModel, FindingModel
from backend.app.db.session import get_db_session
from backend.app.schemas.analytics import AnalyticsSummaryResponse
from backend.app.services.audit.hash_chain import AuditHashChainService

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get(
    "/summary",
    response_model=AnalyticsSummaryResponse,
    summary="Aggregate SRE telemetry, MTTR, agent activity, and audit health (T-028)",
    dependencies=[
        Depends(
            require_roles(
                UserRole.VIEWER,
                UserRole.ENGINEER,
                UserRole.SECURITY_APPROVER,
                UserRole.ADMIN,
            )
        )
    ],
)
async def get_analytics_summary(
    db: AsyncSession = Depends(get_db_session),
    current_user: AuthenticatedUser = Depends(
        require_roles(
            UserRole.VIEWER,
            UserRole.ENGINEER,
            UserRole.SECURITY_APPROVER,
            UserRole.ADMIN,
        )
    ),
) -> AnalyticsSummaryResponse:
    """Return real-time SRE analytics across incidents, actions, snapshots, Hindsight memory, and audit chain."""
    # 1. Incidents aggregation
    inc_res = await db.execute(select(IncidentModel))
    incidents = list(inc_res.scalars().all())

    total_incidents = len(incidents)
    resolved_states = {"RESOLVED", "CLOSED"}
    halted_states = {"HALTED", "ESCALATED"}

    open_incidents = 0
    resolved_or_closed_incidents = 0
    halted_or_escalated_incidents = 0
    mttr_samples: List[float] = []

    by_severity: Dict[str, int] = {"SEV1": 0, "SEV2": 0, "SEV3": 0, "SEV4": 0}
    by_state: Dict[str, int] = {}
    by_knowledge_class: Dict[str, int] = {"KNOWN": 0, "RELATED": 0, "UNKNOWN": 0}

    for inc in incidents:
        state_val = inc.state.value if hasattr(inc.state, "value") else str(inc.state)
        sev_val = inc.severity.value if hasattr(inc.severity, "value") else str(inc.severity)
        kc_val = (
            inc.knowledge_class.value
            if hasattr(inc.knowledge_class, "value")
            else str(inc.knowledge_class or "UNKNOWN")
        )

        by_state[state_val] = by_state.get(state_val, 0) + 1
        by_severity[sev_val] = by_severity.get(sev_val, 0) + 1
        by_knowledge_class[kc_val] = by_knowledge_class.get(kc_val, 0) + 1

        if state_val in resolved_states:
            resolved_or_closed_incidents += 1
            if inc.created_at and inc.updated_at:
                delta = (inc.updated_at - inc.created_at).total_seconds()
                mttr_samples.append(max(0.0, delta))
        elif state_val in halted_states:
            halted_or_escalated_incidents += 1
        else:
            open_incidents += 1

    estimated_mttr_seconds = round(sum(mttr_samples) / len(mttr_samples), 2) if mttr_samples else 0.0

    # 2. Actions & Recovery Points aggregation
    act_res = await db.execute(select(ActionModel))
    actions = list(act_res.scalars().all())

    total_actions_proposed = len(actions)
    actions_succeeded = sum(1 for a in actions if a.status in ("SUCCEEDED", "VERIFIED"))
    actions_rolled_back = sum(1 for a in actions if a.status == "ROLLED_BACK")
    actions_awaiting_approval = sum(1 for a in actions if a.status == "AWAITING_APPROVAL")

    snp_res = await db.execute(select(RecoveryPointModel))
    recovery_points = list(snp_res.scalars().all())
    total_recovery_points_captured = len(recovery_points)

    # 3. Verified Hindsight Memories aggregation
    mem_res = await db.execute(select(MemorySyncModel))
    memory_syncs = list(mem_res.scalars().all())
    verified_memories_retained = sum(
        1
        for m in memory_syncs
        if m.status == "RETAINED" and m.bank in ("iir-verified", settings.HINDSIGHT_BANK_VERIFIED)
    )

    # 4. Specialist Agent Telemetry (A01..A10)
    rep_res = await db.execute(select(AgentReportModel))
    reports = list(rep_res.scalars().all())

    fnd_res = await db.execute(select(FindingModel))
    findings = list(fnd_res.scalars().all())

    report_counts: Dict[str, int] = {}
    for rep in reports:
        report_counts[rep.agent_id] = report_counts.get(rep.agent_id, 0) + 1

    confidences_by_agent: Dict[str, List[float]] = {}
    for fnd in findings:
        confidences_by_agent.setdefault(fnd.agent_id, []).append(float(fnd.confidence))

    # Include any agent from hypotheses if no findings logged directly
    for rep in reports:
        if rep.agent_id not in confidences_by_agent and isinstance(rep.hypotheses, list):
            for h in rep.hypotheses:
                if isinstance(h, dict) and "confidence" in h:
                    confidences_by_agent.setdefault(rep.agent_id, []).append(float(h["confidence"]))

    all_agent_ids = sorted(set(report_counts.keys()) | set(confidences_by_agent.keys()))
    specialist_activity: List[Dict[str, Any]] = []
    for agent_id in all_agent_ids:
        confs = confidences_by_agent.get(agent_id, [])
        avg_conf = round(sum(confs) / len(confs), 2) if confs else 0.0
        specialist_activity.append(
            {
                "agent_id": agent_id,
                "reports_count": report_counts.get(agent_id, 0),
                "avg_confidence": avg_conf,
            }
        )

    # 5. Cryptographic Audit Chain Health
    audit_integrity = await AuditHashChainService.verify_chain_integrity(db)

    return AnalyticsSummaryResponse(
        total_incidents=total_incidents,
        open_incidents=open_incidents,
        resolved_or_closed_incidents=resolved_or_closed_incidents,
        halted_or_escalated_incidents=halted_or_escalated_incidents,
        estimated_mttr_seconds=estimated_mttr_seconds,
        by_severity=by_severity,
        by_state=by_state,
        by_knowledge_class=by_knowledge_class,
        total_actions_proposed=total_actions_proposed,
        actions_succeeded=actions_succeeded,
        actions_rolled_back=actions_rolled_back,
        actions_awaiting_approval=actions_awaiting_approval,
        total_recovery_points_captured=total_recovery_points_captured,
        verified_memories_retained=verified_memories_retained,
        specialist_activity=specialist_activity,
        audit_chain_valid=audit_integrity.valid,
        audit_records_count=audit_integrity.total_records,
    )
