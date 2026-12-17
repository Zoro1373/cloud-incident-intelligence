"""Incident Intake, Lifecycle, Assessment, and Resolution Confirmation REST Endpoints."""

from datetime import datetime, timezone
import logging
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.app.agents.orchestrator import IncidentOrchestrator
from backend.app.api.websocket import incident_ws_manager
from backend.app.core.security import AuthenticatedUser, UserRole, require_roles
from backend.app.db.models.action import ActionModel
from backend.app.db.models.incident import IncidentModel
from backend.app.db.models.memory_sync import MemorySyncModel
from backend.app.db.models.report import AgentReportModel, FindingModel
from backend.app.db.session import get_db_session
from backend.app.schemas.action import ActionDetailResponse
from backend.app.schemas.incident import (
    ConfirmResolutionRequest,
    ConsolidatedAssessment,
    IncidentCreateRequest,
    IncidentResponse,
    IncidentSeverity,
    IncidentSource,
    IncidentState,
    RootCauseStatus,
    VerificationStatus,
)
from backend.app.schemas.intelligence import (
    ChangeImpactReport,
    GeneratedRunbookResponse,
    PostMortemResponse,
    RootCauseCorrelationResult,
)
from backend.app.schemas.memory import HumanConfirmation, IncidentMemoryRecord
from backend.app.schemas.report import (
    AgentReportSchema,
    EvidenceItem,
    FindingKind,
    FindingSchema,
    HypothesisSchema,
    ReportStatus,
)
from backend.app.services.audit.hash_chain import AuditHashChainService
from backend.app.services.intelligence import (
    correlator,
    impact_analyzer,
    postmortem_generator,
    runbook_generator,
)
from backend.app.services.memory import (
    FakeHindsightClient,
    HindsightMemoryService,
    seed_sample_memories,
)

logger = logging.getLogger(__name__)
router = APIRouter()

# Shared memory service singleton for consistent in-memory state during lifecycle
_memory_service: Optional[HindsightMemoryService] = None


async def get_app_memory_service() -> HindsightMemoryService:
    """Retrieve or initialize the active HindsightMemoryService singleton."""
    global _memory_service
    if _memory_service is None:
        fake_client = FakeHindsightClient(base_url="http://localhost:8888")
        _memory_service = HindsightMemoryService(client=fake_client)
        await seed_sample_memories(_memory_service)
    return _memory_service


async def _generate_next_incident_id(db: AsyncSession) -> str:
    """Generate the next sequential incident identifier (INC-2026-NNNN)."""
    count_stmt = select(func.count()).select_from(IncidentModel)
    res = await db.execute(count_stmt)
    count = res.scalar_one() or 0

    candidate_id = f"INC-2026-{(count + 1):04d}"
    # Verify uniqueness
    while True:
        exists_stmt = select(IncidentModel.id).where(IncidentModel.id == candidate_id)
        existing = await db.execute(exists_stmt)
        if not existing.scalar_one_or_none():
            break
        count += 1
        candidate_id = f"INC-2026-{(count + 1):04d}"

    return candidate_id


@router.post(
    "",
    response_model=IncidentResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Submit and orchestrate a new infrastructure incident",
    dependencies=[Depends(require_roles(UserRole.ENGINEER, UserRole.ADMIN))],
)
@router.post(
    "/",
    response_model=IncidentResponse,
    status_code=status.HTTP_202_ACCEPTED,
    include_in_schema=False,
    dependencies=[Depends(require_roles(UserRole.ENGINEER, UserRole.ADMIN))],
)
async def create_incident(
    payload: IncidentCreateRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.ENGINEER, UserRole.ADMIN)),
) -> IncidentResponse:
    """Intake an incident, trigger the multi-agent Orchestrator investigation, and persist findings."""
    incident_id = await _generate_next_incident_id(db)

    # 1. Create initial incident record
    incident = IncidentModel(
        id=incident_id,
        source=IncidentSource.ENGINEER,
        title=payload.title,
        description=payload.description,
        cloud_provider=payload.cloud_provider,
        service=payload.service,
        environment=payload.environment,
        categories=payload.categories,
        severity=payload.severity_hint,
        state=IncidentState.RECEIVED,
        root_cause_status=RootCauseStatus.UNKNOWN,
        verification_status=VerificationStatus.NOT_RUN,
    )
    db.add(incident)
    await db.flush()

    # 2. Append INCIDENT_CREATED audit event
    await AuditHashChainService.append_record(
        session=db,
        actor=current_user.username,
        event_type="INCIDENT_CREATED",
        incident_id=incident_id,
        payload=payload.model_dump(),
    )

    # 3. Execute LangGraph Orchestrator
    mem_service = await get_app_memory_service()
    orchestrator = IncidentOrchestrator(memory_service=mem_service)

    final_state = await orchestrator.investigate_incident(
        incident_id=incident_id,
        title=payload.title,
        description=payload.description,
        service=payload.service,
        cloud_provider=payload.cloud_provider,
        environment=payload.environment,
        severity=payload.severity_hint.value if hasattr(payload.severity_hint, "value") else str(payload.severity_hint),
        symptoms=[],
        categories=payload.categories,
        db_session=db,
    )

    # 4. Append INCIDENT_ASSESSED audit event
    await AuditHashChainService.append_record(
        session=db,
        actor="ORCH",
        event_type="INCIDENT_ASSESSED",
        incident_id=incident_id,
        payload={
            "state": final_state.get("state"),
            "categories": final_state.get("categories"),
            "knowledge_class": final_state.get("knowledge_classification", {}).get("knowledge_class"),
        },
    )

    await db.commit()
    await db.refresh(incident)

    await incident_ws_manager.broadcast_incident_event(
        incident_id=incident_id,
        event_type="INCIDENT_ASSESSED",
        payload={"state": str(incident.state), "knowledge_class": str(incident.knowledge_class)},
    )

    return IncidentResponse.model_validate(incident)


@router.get(
    "",
    response_model=List[IncidentResponse],
    summary="List and filter incidents",
    dependencies=[Depends(require_roles(UserRole.VIEWER, UserRole.ENGINEER, UserRole.SECURITY_APPROVER, UserRole.ADMIN))],
)
@router.get(
    "/",
    response_model=List[IncidentResponse],
    include_in_schema=False,
    dependencies=[Depends(require_roles(UserRole.VIEWER, UserRole.ENGINEER, UserRole.SECURITY_APPROVER, UserRole.ADMIN))],
)
async def list_incidents(
    state: Optional[str] = Query(None, description="Filter by lifecycle state"),
    severity: Optional[str] = Query(None, description="Filter by severity"),
    service: Optional[str] = Query(None, description="Filter by service"),
    db: AsyncSession = Depends(get_db_session),
    current_user: AuthenticatedUser = Depends(
        require_roles(UserRole.VIEWER, UserRole.ENGINEER, UserRole.SECURITY_APPROVER, UserRole.ADMIN)
    ),
) -> List[IncidentResponse]:
    """Retrieve list of incidents with optional filters."""
    stmt = select(IncidentModel).order_by(IncidentModel.created_at.desc())
    if state:
        stmt = stmt.where(IncidentModel.state == state)
    if severity:
        stmt = stmt.where(IncidentModel.severity == severity)
    if service:
        stmt = stmt.where(IncidentModel.service == service)

    res = await db.execute(stmt)
    records = res.scalars().all()
    return [IncidentResponse.model_validate(r) for r in records]


@router.get(
    "/{incident_id}",
    response_model=IncidentResponse,
    summary="Get full incident details",
    dependencies=[Depends(require_roles(UserRole.VIEWER, UserRole.ENGINEER, UserRole.SECURITY_APPROVER, UserRole.ADMIN))],
)
async def get_incident(
    incident_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: AuthenticatedUser = Depends(
        require_roles(UserRole.VIEWER, UserRole.ENGINEER, UserRole.SECURITY_APPROVER, UserRole.ADMIN)
    ),
) -> IncidentResponse:
    """Retrieve an incident by its unique identifier."""
    stmt = select(IncidentModel).where(IncidentModel.id == incident_id)
    res = await db.execute(stmt)
    incident = res.scalar_one_or_none()
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Incident '{incident_id}' not found")
    return IncidentResponse.model_validate(incident)


@router.get(
    "/{incident_id}/reports",
    response_model=List[AgentReportSchema],
    summary="Get specialist diagnostic reports and findings for an incident",
    dependencies=[Depends(require_roles(UserRole.VIEWER, UserRole.ENGINEER, UserRole.SECURITY_APPROVER, UserRole.ADMIN))],
)
async def get_incident_reports(
    incident_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: AuthenticatedUser = Depends(
        require_roles(UserRole.VIEWER, UserRole.ENGINEER, UserRole.SECURITY_APPROVER, UserRole.ADMIN)
    ),
) -> List[AgentReportSchema]:
    """Retrieve all specialist diagnostic reports and atomic findings compiled for this incident."""
    # Fetch reports
    rep_stmt = select(AgentReportModel).where(AgentReportModel.incident_id == incident_id)
    rep_res = await db.execute(rep_stmt)
    report_models = list(rep_res.scalars().all())

    # Fetch findings
    fnd_stmt = select(FindingModel).where(FindingModel.incident_id == incident_id)
    fnd_res = await db.execute(fnd_stmt)
    finding_models = list(fnd_res.scalars().all())

    findings_by_agent: Dict[str, List[FindingSchema]] = {}
    for fm in finding_models:
        evidence_items = [
            EvidenceItem(
                tool_call_id=e.get("tool_call_id", ""),
                excerpt_sha256=e.get("excerpt_sha256", ""),
                excerpt=e.get("excerpt", ""),
            )
            for e in fm.evidence
        ]
        fs = FindingSchema(
            id=fm.id,
            agent_id=fm.agent_id,
            kind=FindingKind(fm.kind),
            statement=fm.statement,
            evidence=evidence_items,
            confidence=fm.confidence,
            time_range=fm.time_range,
            disproved_by=fm.disproved_by,
        )
        findings_by_agent.setdefault(fm.agent_id, []).append(fs)

    output: List[AgentReportSchema] = []
    for rm in report_models:
        hypotheses = [
            HypothesisSchema(
                statement=h.get("statement", ""),
                confidence=h.get("confidence", 0.5),
                would_be_disproved_by=h.get("would_be_disproved_by", ""),
            )
            for h in rm.hypotheses
        ]
        agent_findings = findings_by_agent.get(rm.agent_id, [])
        output.append(
            AgentReportSchema(
                schema_version=rm.schema_version,
                incident_id=rm.incident_id,
                agent_id=rm.agent_id,
                status=ReportStatus(rm.status),
                findings=agent_findings,
                hypotheses=hypotheses,
                could_not_verify=rm.could_not_verify,
                memory_candidates=rm.memory_candidates,
                created_at=rm.created_at,
            )
        )

    return output


@router.get(
    "/{incident_id}/assessment",
    response_model=ConsolidatedAssessment,
    summary="Get Orchestrator consolidated assessment and conflict analysis",
    dependencies=[Depends(require_roles(UserRole.VIEWER, UserRole.ENGINEER, UserRole.SECURITY_APPROVER, UserRole.ADMIN))],
)
async def get_incident_assessment(
    incident_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: AuthenticatedUser = Depends(
        require_roles(UserRole.VIEWER, UserRole.ENGINEER, UserRole.SECURITY_APPROVER, UserRole.ADMIN)
    ),
) -> ConsolidatedAssessment:
    """Retrieve consolidated assessment, ranked root causes, and candidate remediation actions."""
    stmt = select(IncidentModel).where(IncidentModel.id == incident_id)
    res = await db.execute(stmt)
    incident = res.scalar_one_or_none()
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Incident '{incident_id}' not found")

    # Fetch findings
    fnd_stmt = select(FindingModel).where(FindingModel.incident_id == incident_id)
    fnd_res = await db.execute(fnd_stmt)
    findings = list(fnd_res.scalars().all())

    # Fetch actions
    act_stmt = select(ActionModel).where(ActionModel.incident_id == incident_id)
    act_res = await db.execute(act_stmt)
    actions = list(act_res.scalars().all())

    ranked_causes = [
        {
            "statement": f.statement,
            "confidence": f.confidence,
            "kind": f.kind,
            "agent_id": f.agent_id,
            "evidence_count": len(f.evidence),
        }
        for f in findings
    ]

    remediation_plan = [
        {
            "action_id": a.id,
            "tool": a.tool,
            "parameters": a.parameters,
            "target_resources": a.target_resources,
            "rationale": a.rationale,
            "risk_level": a.risk_level,
            "parameters_hash": a.parameters_hash,
        }
        for a in actions
    ]

    return ConsolidatedAssessment(
        incident_id=incident_id,
        ranked_causes=ranked_causes,
        conflicts=[],
        remediation_plan=remediation_plan,
    )


@router.get(
    "/{incident_id}/memory",
    summary="Get recalled Hindsight memories with verification provenance",
    dependencies=[Depends(require_roles(UserRole.VIEWER, UserRole.ENGINEER, UserRole.SECURITY_APPROVER, UserRole.ADMIN))],
)
async def get_incident_memory(
    incident_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: AuthenticatedUser = Depends(
        require_roles(UserRole.VIEWER, UserRole.ENGINEER, UserRole.SECURITY_APPROVER, UserRole.ADMIN)
    ),
) -> Dict[str, Any]:
    """Retrieve recalled memory items linked to this incident with VERIFIED or UNVERIFIED provenance."""
    stmt = select(IncidentModel).where(IncidentModel.id == incident_id)
    res = await db.execute(stmt)
    incident = res.scalar_one_or_none()
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Incident '{incident_id}' not found")

    mem_service = await get_app_memory_service()
    query = f"{incident.service} {' '.join(incident.symptoms)} {incident.title}".strip()
    recall_resp = await mem_service.recall_similar_incidents(query=query, requesting_agent="ORCH", top_k=5)

    return recall_resp.model_dump()


@router.post(
    "/{incident_id}/confirm-resolution",
    response_model=IncidentResponse,
    summary="Human confirmation of root cause & resolution (gates Hindsight verified retention)",
    dependencies=[Depends(require_roles(UserRole.ENGINEER, UserRole.ADMIN))],
)
async def confirm_incident_resolution(
    incident_id: str,
    payload: ConfirmResolutionRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.ENGINEER, UserRole.ADMIN)),
) -> IncidentResponse:
    """Record human engineer confirmation, close the incident, and promote to the verified Hindsight memory bank."""
    stmt = select(IncidentModel).where(IncidentModel.id == incident_id)
    res = await db.execute(stmt)
    incident = res.scalar_one_or_none()
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Incident '{incident_id}' not found")

    now_iso = datetime.now(timezone.utc).isoformat()
    human_conf = {
        "user": current_user.username,
        "timestamp": now_iso,
        "notes": payload.notes,
    }

    # Update incident state
    incident.human_confirmation = human_conf
    incident.verification_status = VerificationStatus.PASSED
    incident.root_cause_status = payload.root_cause_status or RootCauseStatus.CONFIRMED
    incident.state = IncidentState.CLOSED
    if not incident.resolution_summary:
        incident.resolution_summary = f"Resolution confirmed by {current_user.username}: {payload.notes}"

    # Retain to Hindsight iir-verified bank
    mem_service = await get_app_memory_service()
    record = IncidentMemoryRecord(
        incident_id=incident.id,
        title=incident.title,
        cloud_provider=incident.cloud_provider,
        service=incident.service,
        environment=incident.environment,
        categories=incident.categories,
        severity=incident.severity.value if hasattr(incident.severity, "value") else str(incident.severity),
        state="CLOSED",
        verification_status="PASSED",
        symptoms=incident.symptoms,
        root_cause_summary=incident.root_cause_summary or "Confirmed root cause",
        resolution_summary=incident.resolution_summary or "Confirmed resolution",
        human_confirmation=HumanConfirmation(
            user=current_user.username,
            timestamp=now_iso,
            notes=payload.notes,
        ),
    )

    try:
        await mem_service.retain_verified_incident(record)
    except Exception as exc:
        logger.error("Failed retaining verified memory for %s: %s", incident_id, exc)

    # Persist MemorySync record
    content_sha256 = record.compute_sha256()
    sync_model = MemorySyncModel(
        incident_id=incident.id,
        bank="iir-verified",
        status="RETAINED",
        retained_at=datetime.now(timezone.utc),
        content_sha256=content_sha256,
    )
    db.add(sync_model)

    # Append audit trail
    await AuditHashChainService.append_record(
        session=db,
        actor=current_user.username,
        event_type="INCIDENT_RESOLUTION_CONFIRMED",
        incident_id=incident.id,
        payload={
            "confirmed_by": current_user.username,
            "notes": payload.notes,
            "verification_status": "PASSED",
            "state": "CLOSED",
        },
    )

    await db.commit()
    await db.refresh(incident)

    await incident_ws_manager.broadcast_incident_event(
        incident_id=incident_id,
        event_type="INCIDENT_RESOLUTION_CONFIRMED",
        payload={"state": "CLOSED", "verification_status": "PASSED", "confirmed_by": current_user.username},
    )

    return IncidentResponse.model_validate(incident)


@router.post(
    "/{incident_id}/stop",
    response_model=Dict[str, Any],
    summary="Per-incident emergency stop killswitch",
    dependencies=[Depends(require_roles(UserRole.ENGINEER, UserRole.ADMIN, UserRole.SECURITY_APPROVER))],
)
async def stop_incident(
    incident_id: str,
    reason: str = Query("Manual emergency halt requested", description="Reason for stopping execution"),
    db: AsyncSession = Depends(get_db_session),
    current_user: AuthenticatedUser = Depends(
        require_roles(UserRole.ENGINEER, UserRole.ADMIN, UserRole.SECURITY_APPROVER)
    ),
) -> Dict[str, Any]:
    """Halt all active and pending remediation execution for this incident."""
    from supervisor.app.controls.emergency_stop import emergency_stop_controller

    stmt = select(IncidentModel).where(IncidentModel.id == incident_id)
    res = await db.execute(stmt)
    incident = res.scalar_one_or_none()
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Incident '{incident_id}' not found")

    # Halt incident
    incident.state = "HALTED"

    # Halt any active or pending actions
    act_stmt = select(ActionModel).where(
        ActionModel.incident_id == incident_id,
        ActionModel.status.in_(["PROPOSED", "AWAITING_APPROVAL", "APPROVED", "EXECUTING"]),
    )
    act_res = await db.execute(act_stmt)
    actions = act_res.scalars().all()
    for act in actions:
        act.status = "HALTED"

    # Engage emergency stop controller
    emergency_stop_controller.trigger_incident_stop(
        incident_id=incident_id,
        actor=current_user.username,
        reason=reason,
    )

    # Log to audit trail
    await AuditHashChainService.append_record(
        session=db,
        actor=current_user.username,
        event_type="INCIDENT_EMERGENCY_STOP",
        incident_id=incident_id,
        payload={
            "halted_by": current_user.username,
            "reason": reason,
            "actions_halted_count": len(actions),
        },
    )

    await db.commit()

    await incident_ws_manager.broadcast_incident_event(
        incident_id=incident_id,
        event_type="INCIDENT_EMERGENCY_STOP",
        payload={"state": "HALTED", "actions_halted": len(actions), "reason": reason},
    )

    return {
        "incident_id": incident_id,
        "state": "HALTED",
        "actions_halted": len(actions),
        "message": f"Emergency stop activated for incident '{incident_id}'. Remediation halted.",
    }


@router.get(
    "/{incident_id}/actions",
    response_model=List[ActionDetailResponse],
    summary="List remediation actions and recovery points for an incident",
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
async def get_incident_actions(
    incident_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: AuthenticatedUser = Depends(
        require_roles(
            UserRole.VIEWER,
            UserRole.ENGINEER,
            UserRole.SECURITY_APPROVER,
            UserRole.ADMIN,
        )
    ),
) -> List[ActionDetailResponse]:
    """Retrieve all actions and captured recovery points linked to an incident."""
    inc_stmt = select(IncidentModel.id).where(IncidentModel.id == incident_id)
    inc_res = await db.execute(inc_stmt)
    if not inc_res.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Incident '{incident_id}' not found")

    stmt = (
        select(ActionModel)
        .options(selectinload(ActionModel.recovery_points))
        .where(ActionModel.incident_id == incident_id)
    )
    res = await db.execute(stmt)
    actions = res.scalars().all()
    return [ActionDetailResponse.model_validate(a) for a in actions]


@router.get(
    "/{incident_id}/postmortem",
    response_model=PostMortemResponse,
    summary="Generate or retrieve blameless post-mortem report (T-023)",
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
async def get_incident_postmortem(
    incident_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: AuthenticatedUser = Depends(
        require_roles(
            UserRole.VIEWER,
            UserRole.ENGINEER,
            UserRole.SECURITY_APPROVER,
            UserRole.ADMIN,
        )
    ),
) -> PostMortemResponse:
    """Generate an automated, audit-backed blameless post-mortem for the incident."""
    mem_service = await get_app_memory_service()
    try:
        return await postmortem_generator.generate_postmortem(
            session=db,
            incident_id=incident_id,
            memory_service=mem_service,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.get(
    "/{incident_id}/correlation",
    response_model=RootCauseCorrelationResult,
    summary="Retrieve root-cause correlation and causal graph",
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
async def get_incident_correlation(
    incident_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: AuthenticatedUser = Depends(
        require_roles(
            UserRole.VIEWER,
            UserRole.ENGINEER,
            UserRole.SECURITY_APPROVER,
            UserRole.ADMIN,
        )
    ),
) -> RootCauseCorrelationResult:
    """Retrieve multi-agent root cause correlation and multi-tier causal chain."""
    mem_service = await get_app_memory_service()
    try:
        return await correlator.correlate_incident(
            session=db,
            incident_id=incident_id,
            memory_service=mem_service,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.get(
    "/{incident_id}/runbook",
    response_model=GeneratedRunbookResponse,
    summary="Generate intelligent runbook with anti-pattern guards",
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
async def get_incident_runbook(
    incident_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: AuthenticatedUser = Depends(
        require_roles(
            UserRole.VIEWER,
            UserRole.ENGINEER,
            UserRole.SECURITY_APPROVER,
            UserRole.ADMIN,
        )
    ),
) -> GeneratedRunbookResponse:
    """Generate structured 5-phase execution runbook for the incident."""
    mem_service = await get_app_memory_service()
    try:
        return await runbook_generator.generate_runbook(
            session=db,
            incident_id=incident_id,
            memory_service=mem_service,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.get(
    "/{incident_id}/change-impact",
    response_model=ChangeImpactReport,
    summary="Analyze change impact, blast radius, and SLA risks",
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
async def get_incident_change_impact(
    incident_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: AuthenticatedUser = Depends(
        require_roles(
            UserRole.VIEWER,
            UserRole.ENGINEER,
            UserRole.SECURITY_APPROVER,
            UserRole.ADMIN,
        )
    ),
) -> ChangeImpactReport:
    """Analyze dependency blast radius and calculate risk profile for the incident."""
    try:
        return await impact_analyzer.analyze_impact(
            session=db,
            incident_id=incident_id,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


