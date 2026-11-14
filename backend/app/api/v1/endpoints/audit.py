"""Audit log API endpoints for security approvers and administrators."""

from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.security import AuthenticatedUser, UserRole, require_roles
from backend.app.db.models.audit import AuditRecordModel
from backend.app.db.session import get_db_session
from backend.app.schemas.audit import (
    AuditChainVerificationResult,
    AuditCheckpoint,
    AuditRecordResponse,
)
from backend.app.services.audit.hash_chain import AuditHashChainService

router = APIRouter()


@router.get(
    "",
    response_model=List[AuditRecordResponse],
    summary="List tamper-evident audit records",
    dependencies=[Depends(require_roles(UserRole.SECURITY_APPROVER, UserRole.ADMIN))],
)
@router.get(
    "/",
    response_model=List[AuditRecordResponse],
    include_in_schema=False,
    dependencies=[Depends(require_roles(UserRole.SECURITY_APPROVER, UserRole.ADMIN))],
)
async def list_audit_records(
    incident_id: Optional[str] = Query(None, description="Filter audit events by incident ID"),
    db: AsyncSession = Depends(get_db_session),
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.SECURITY_APPROVER, UserRole.ADMIN)),
) -> List[AuditRecordResponse]:
    """Retrieve audit records in sequence order. Requires SECURITY_APPROVER or ADMIN role."""
    stmt = select(AuditRecordModel).order_by(AuditRecordModel.seq.asc())
    if incident_id:
        stmt = stmt.where(AuditRecordModel.incident_id == incident_id)

    res = await db.execute(stmt)
    records = res.scalars().all()
    return [AuditRecordResponse.model_validate(r) for r in records]


@router.get(
    "/verify",
    response_model=AuditChainVerificationResult,
    summary="Verify cryptographic SHA-256 audit chain integrity",
    dependencies=[Depends(require_roles(UserRole.SECURITY_APPROVER, UserRole.ADMIN))],
)
async def verify_audit_chain(
    db: AsyncSession = Depends(get_db_session),
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.SECURITY_APPROVER, UserRole.ADMIN)),
) -> AuditChainVerificationResult:
    """Verifies that every block in the audit chain has valid prev_hash linkage and tamper-free SHA-256 signatures."""
    return await AuditHashChainService.verify_chain_integrity(db)


@router.get(
    "/checkpoint",
    response_model=AuditCheckpoint,
    summary="Export latest anchor checkpoint for external anchoring",
    dependencies=[Depends(require_roles(UserRole.SECURITY_APPROVER, UserRole.ADMIN))],
)
async def get_audit_checkpoint(
    db: AsyncSession = Depends(get_db_session),
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.SECURITY_APPROVER, UserRole.ADMIN)),
) -> AuditCheckpoint:
    """Retrieves the latest audit anchor checkpoint (sequence and SHA-256 hash)."""
    return await AuditHashChainService.export_anchor_checkpoint(db)

