"""System Administrative Controls REST Endpoints."""

from typing import Any, Dict
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.security import AuthenticatedUser, UserRole, require_roles
from backend.app.db.session import get_db_session
from backend.app.services.audit.hash_chain import AuditHashChainService
from supervisor.app.controls.emergency_stop import emergency_stop_controller

router = APIRouter(prefix="/system", tags=["System Controls"])


@router.post(
    "/stop",
    response_model=Dict[str, Any],
    summary="Global emergency killswitch",
    dependencies=[Depends(require_roles(UserRole.ADMIN))],
)
async def trigger_global_emergency_stop(
    reason: str = Query("Global administrative emergency halt engaged", description="Reason for system halt"),
    db: AsyncSession = Depends(get_db_session),
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.ADMIN)),
) -> Dict[str, Any]:
    """Activate global emergency killswitch halting all remediation execution across the platform."""
    emergency_stop_controller.trigger_global_stop(
        actor=current_user.username,
        reason=reason,
    )

    await AuditHashChainService.append_record(
        session=db,
        actor=current_user.username,
        event_type="SYSTEM_EMERGENCY_STOP",
        incident_id="SYSTEM",
        payload={
            "triggered_by": current_user.username,
            "reason": reason,
            "global_killswitch_active": True,
        },
    )

    await db.commit()

    return {
        "global_killswitch_active": True,
        "triggered_by": current_user.username,
        "message": "Global emergency killswitch activated. All infrastructure remediation halted system-wide.",
    }


@router.post(
    "/reset-stop",
    response_model=Dict[str, Any],
    summary="Reset global and incident emergency stops",
    dependencies=[Depends(require_roles(UserRole.ADMIN))],
)
async def reset_emergency_stops(
    reason: str = Query("Administrative reset of emergency stops", description="Reason for reset"),
    db: AsyncSession = Depends(get_db_session),
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.ADMIN)),
) -> Dict[str, Any]:
    """Reset all active emergency stops."""
    emergency_stop_controller.reset_stops()

    await AuditHashChainService.append_record(
        session=db,
        actor=current_user.username,
        event_type="SYSTEM_EMERGENCY_STOP_RESET",
        incident_id="SYSTEM",
        payload={
            "reset_by": current_user.username,
            "reason": reason,
        },
    )

    await db.commit()

    return {
        "global_killswitch_active": False,
        "halted_incidents_count": 0,
        "message": "All emergency stops have been reset.",
    }

