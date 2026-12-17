"""Advanced Phase 7 SRE Reliability & Chaos Engineering REST Endpoints (T-016, T-029)."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.v1.endpoints.incidents import get_app_memory_service
from backend.app.core.config import settings
from backend.app.core.security import AuthenticatedUser, UserRole, require_roles
from backend.app.db.session import get_db_session
from backend.app.schemas.advanced import (
    AgentBehaviorReportResponse,
    FailureSimulationRequest,
    FailureSimulationResponse,
    IncidentReplayResponse,
    PredictiveAlertResponse,
    PredictiveCheckRequest,
    SLADowntimeEstimateResponse,
)
from backend.app.services.advanced import (
    ProductionSimulationBlockedError,
    agent_behavior_monitor,
    failure_simulator,
    predictive_detector,
    replay_engine,
    sla_estimator,
)

router = APIRouter(prefix="/advanced", tags=["Advanced SRE"])


@router.post(
    "/predict",
    response_model=PredictiveAlertResponse,
    summary="Evaluate metric trend slope and predict time-to-threshold breach (F12)",
    dependencies=[Depends(require_roles(UserRole.ENGINEER, UserRole.ADMIN))],
)
async def predict_failure(
    payload: PredictiveCheckRequest,
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.ENGINEER, UserRole.ADMIN)),
) -> PredictiveAlertResponse:
    """Analyze time-series metric slope and attach Hindsight preventive precedents."""
    mem_service = await get_app_memory_service()
    return await predictive_detector.evaluate_trend(request=payload, memory_service=mem_service)


@router.post(
    "/replay/{incident_id}",
    response_model=IncidentReplayResponse,
    summary="Replay audit timeline and evaluate Hindsight memory evolution (F15)",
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
async def replay_incident(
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
) -> IncidentReplayResponse:
    """Replay recorded audit steps and compare historical vs. current Hindsight classification."""
    mem_service = await get_app_memory_service()
    try:
        return await replay_engine.replay_incident(
            session=db,
            incident_id=incident_id,
            memory_service=mem_service,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post(
    "/simulate",
    response_model=FailureSimulationResponse,
    summary="Inject safe simulated fault into non-production environment (T-016)",
    dependencies=[Depends(require_roles(UserRole.ENGINEER, UserRole.ADMIN))],
)
async def simulate_failure(
    payload: FailureSimulationRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.ENGINEER, UserRole.ADMIN)),
) -> FailureSimulationResponse:
    """Run controlled fault injection in non-production environments (strictly blocked in prod)."""
    if settings.ENVIRONMENT.lower() == "prod" or payload.environment.lower() == "prod":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Failure simulation is strictly forbidden when ENVIRONMENT=prod.",
        )

    mem_service = await get_app_memory_service()
    try:
        return await failure_simulator.run_simulation(
            session=db,
            request=payload,
            actor=current_user.username,
            memory_service=mem_service,
        )
    except ProductionSimulationBlockedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.get(
    "/agent-behavior",
    response_model=AgentBehaviorReportResponse,
    summary="Monitor specialist agent failure rates and confidence drift (F16)",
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
async def get_agent_behavior(
    db: AsyncSession = Depends(get_db_session),
    current_user: AuthenticatedUser = Depends(
        require_roles(
            UserRole.VIEWER,
            UserRole.ENGINEER,
            UserRole.SECURITY_APPROVER,
            UserRole.ADMIN,
        )
    ),
) -> AgentBehaviorReportResponse:
    """Evaluate agent reliability and detect behavioral drift across A01-A10."""
    return await agent_behavior_monitor.evaluate_fleet_behavior(session=db)


@router.get(
    "/sla-risk/{incident_id}",
    response_model=SLADowntimeEstimateResponse,
    summary="Estimate incident downtime and monthly SLO error-budget burn",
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
async def get_sla_risk(
    incident_id: str,
    slo_target_pct: float = Query(99.9, ge=90.0, le=99.999, description="Target monthly availability percentage"),
    db: AsyncSession = Depends(get_db_session),
    current_user: AuthenticatedUser = Depends(
        require_roles(
            UserRole.VIEWER,
            UserRole.ENGINEER,
            UserRole.SECURITY_APPROVER,
            UserRole.ADMIN,
        )
    ),
) -> SLADowntimeEstimateResponse:
    """Calculate projected downtime and error budget burn for an incident."""
    try:
        return await sla_estimator.estimate_sla_risk(
            session=db,
            incident_id=incident_id,
            slo_target_pct=slo_target_pct,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
