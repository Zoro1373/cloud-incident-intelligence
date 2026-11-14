"""Actions REST API Endpoints."""

from typing import Any, Dict
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.security import AuthenticatedUser, UserRole, require_roles
from backend.app.db.models.action import ActionModel
from backend.app.db.models.incident import IncidentModel
from backend.app.db.session import get_db_session
from backend.app.schemas.action import ActionResponse
from supervisor.app.service import SupervisorService

router = APIRouter(prefix="/actions", tags=["Actions"])


@router.get(
    "/{action_id}",
    response_model=ActionResponse,
    dependencies=[Depends(require_roles(UserRole.VIEWER, UserRole.ENGINEER, UserRole.SECURITY_APPROVER, UserRole.ADMIN))],
)
async def get_action_details(
    action_id: str,
    db: AsyncSession = Depends(get_db_session),
    current_user: AuthenticatedUser = Depends(
        require_roles(UserRole.VIEWER, UserRole.ENGINEER, UserRole.SECURITY_APPROVER, UserRole.ADMIN)
    ),
) -> ActionResponse:
    """Retrieve detailed state and risk classification for a remediation action."""
    stmt = select(ActionModel).where(ActionModel.id == action_id)
    res = await db.execute(stmt)
    action = res.scalars().first()
    if not action:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Action '{action_id}' not found",
        )
    return ActionResponse.model_validate(action)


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
