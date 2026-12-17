"""Actions REST API Endpoints."""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.app.core.security import AuthenticatedUser, UserRole, require_roles
from backend.app.db.models.action import ActionModel
from backend.app.db.models.incident import IncidentModel
from backend.app.db.session import get_db_session
from backend.app.schemas.action import ActionDetailResponse
from supervisor.app.service import SupervisorService

router = APIRouter(prefix="/actions", tags=["Actions"])


@router.get(
    "",
    response_model=List[ActionDetailResponse],
    summary="List remediation actions and captured recovery points",
    dependencies=[Depends(require_roles(UserRole.VIEWER, UserRole.ENGINEER, UserRole.SECURITY_APPROVER, UserRole.ADMIN))],
)
@router.get(
    "/",
    response_model=List[ActionDetailResponse],
    include_in_schema=False,
    dependencies=[Depends(require_roles(UserRole.VIEWER, UserRole.ENGINEER, UserRole.SECURITY_APPROVER, UserRole.ADMIN))],
)
async def list_actions(
    incident_id: Optional[str] = Query(None, description="Filter actions by incident ID"),
    db: AsyncSession = Depends(get_db_session),
    current_user: AuthenticatedUser = Depends(
        require_roles(UserRole.VIEWER, UserRole.ENGINEER, UserRole.SECURITY_APPROVER, UserRole.ADMIN)
    ),
) -> List[ActionDetailResponse]:
    """List remediation actions (optionally filtered by incident_id) with pre-action recovery snapshots."""
    stmt = select(ActionModel).options(selectinload(ActionModel.recovery_points))
    if incident_id:
        stmt = stmt.where(ActionModel.incident_id == incident_id)

    res = await db.execute(stmt)
    actions = res.scalars().all()
    return [ActionDetailResponse.model_validate(act) for act in actions]


@router.get(
    "/{action_id}",
    response_model=ActionDetailResponse,
    dependencies=[Depends(require_roles(UserRole.VIEWER, UserRole.ENGINEER, UserRole.SECURITY_APPROVER, UserRole.ADMIN))],
)
async def get_action_details(
    action_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: AuthenticatedUser = Depends(
        require_roles(UserRole.VIEWER, UserRole.ENGINEER, UserRole.SECURITY_APPROVER, UserRole.ADMIN)
    ),
) -> ActionDetailResponse:
    """Retrieve detailed state, risk classification, and recovery points for a remediation action."""
    stmt = (
        select(ActionModel)
        .options(selectinload(ActionModel.recovery_points))
        .where(ActionModel.id == action_id)
    )
    res = await db.execute(stmt)
    action = res.scalars().first()
    if not action:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Action '{action_id}' not found",
        )
    return ActionDetailResponse.model_validate(action)


@router.post(
    "/{action_id}/evaluate",
    response_model=Dict[str, Any],
    dependencies=[Depends(require_roles(UserRole.ENGINEER, UserRole.ADMIN, UserRole.SECURITY_APPROVER))],
)
async def evaluate_action_proposal(
    action_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: AuthenticatedUser = Depends(
        require_roles(UserRole.ENGINEER, UserRole.ADMIN, UserRole.SECURITY_APPROVER)
    ),
) -> Dict[str, Any]:
    """Submit a proposed action to the Security Supervisor for policy evaluation & approval gating."""
    stmt = select(ActionModel).where(ActionModel.id == action_id)
    res = await db.execute(stmt)
    action = res.scalars().first()
    if not action:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Action '{action_id}' not found",
        )

    inc_stmt = select(IncidentModel).where(IncidentModel.id == action.incident_id)
    inc_res = await db.execute(inc_stmt)
    incident = inc_res.scalars().first()
    env = incident.environment if incident else "dev"

    supervisor = SupervisorService()
    result = await supervisor.evaluate_and_register_proposal(session=db, action=action, environment=env)
    await db.commit()
    return result
