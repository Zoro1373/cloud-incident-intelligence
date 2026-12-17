"""Approvals REST API Endpoints."""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.websocket import incident_ws_manager
from backend.app.core.security import AuthenticatedUser, UserRole, require_roles
from backend.app.db.models.approval import ApprovalModel
from backend.app.db.session import get_db_session
from backend.app.schemas.approval import ApprovalDecisionRequest, ApprovalResponse
from supervisor.app.service import (
    ApprovalExpiredError,
    L3ConfirmationError,
    ParameterHashMismatchError,
    PermissionDeniedError,
    SupervisorService,
    SupervisorServiceError,
)

router = APIRouter(prefix="/approvals", tags=["Approvals"])


@router.get(
    "",
    response_model=List[ApprovalResponse],
    dependencies=[Depends(require_roles(UserRole.ENGINEER, UserRole.SECURITY_APPROVER, UserRole.ADMIN))],
)
async def list_approvals(
    status_filter: Optional[str] = Query(None, alias="status"),
    db: AsyncSession = Depends(get_db_session),
    current_user: AuthenticatedUser = Depends(
        require_roles(UserRole.ENGINEER, UserRole.SECURITY_APPROVER, UserRole.ADMIN)
    ),
) -> List[ApprovalResponse]:
    """List pending and historical human approval requests."""
    stmt = select(ApprovalModel)
    if status_filter:
        if status_filter.lower() == "pending":
            stmt = stmt.where(ApprovalModel.decision == None)
        else:
            stmt = stmt.where(ApprovalModel.decision == status_filter.upper())

    res = await db.execute(stmt)
    approvals = res.scalars().all()
    return [ApprovalResponse.model_validate(appr) for appr in approvals]


@router.post(
    "/{approval_id}/decision",
    response_model=Dict[str, Any],
    dependencies=[Depends(require_roles(UserRole.ENGINEER, UserRole.SECURITY_APPROVER, UserRole.ADMIN))],
)
async def submit_approval_decision(
    approval_id: str,
    payload: ApprovalDecisionRequest,
    db: AsyncSession = Depends(get_db_session),
    current_user: AuthenticatedUser = Depends(
        require_roles(UserRole.ENGINEER, UserRole.SECURITY_APPROVER, UserRole.ADMIN)
    ),
) -> Dict[str, Any]:
    """Submit human approval or rejection decision with cryptographic TOCTOU hash binding."""
    supervisor = SupervisorService()

    additional_confirmation = None
    if payload.confirm_resource_name:
        additional_confirmation = {"confirmed_target_resource": payload.confirm_resource_name}

    try:
        result = await supervisor.handle_approval_decision(
            session=db,
            approval_id=approval_id,
            decision=payload.decision.value,
            approver_user=current_user.username,
            user_role=current_user.role.value if hasattr(current_user.role, "value") else str(current_user.role),
            parameters_hash=payload.parameters_hash,
            comment=payload.comment,
            additional_confirmation=additional_confirmation,
        )
        await db.commit()
        if result.get("incident_id"):
            await incident_ws_manager.broadcast_incident_event(
                incident_id=result["incident_id"],
                event_type="APPROVAL_DECISION_SUBMITTED",
                payload=result,
            )
        return result
    except ApprovalExpiredError as exc:
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except PermissionDeniedError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc
    except (ParameterHashMismatchError, L3ConfirmationError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except SupervisorServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
