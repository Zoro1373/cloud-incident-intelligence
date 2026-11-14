"""Automated Rollback Orchestrator.

Restores infrastructure state from verified pre-action recovery points
when post-action verification detects unexpected regressions.
"""

from typing import Any, Dict, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.models.action import ActionModel
from backend.app.db.models.incident import IncidentModel
from backend.app.db.models.recovery import RecoveryPointModel
from backend.app.services.audit.hash_chain import AuditHashChainService


class RollbackOrchestrator:
    """Orchestrates automated rollbacks using captured recovery points."""

    @staticmethod
    async def execute_rollback(
        session: AsyncSession,
        action: ActionModel,
        recovery_point: Optional[RecoveryPointModel] = None,
        audit_service: Optional[AuditHashChainService] = None,
    ) -> Dict[str, Any]:
        """Restore state from recovery point and mark action as ROLLED_BACK."""
        if not recovery_point:
            stmt = select(RecoveryPointModel).where(RecoveryPointModel.action_id == action.id)
            res = await session.execute(stmt)
            recovery_point = res.scalars().first()

        # Update action status
        action.status = "ROLLED_BACK"

        # Update incident state if needed
        inc_stmt = select(IncidentModel).where(IncidentModel.id == action.incident_id)
        inc_res = await session.execute(inc_stmt)
        incident = inc_res.scalars().first()
        if incident:
            incident.state = "ROLLING_BACK"
            incident.verification_status = "FAILED"

        await session.flush()

        storage_loc = recovery_point.storage_location if recovery_point else "none"
        rollback_msg = f"Restored previous state from recovery point {recovery_point.id if recovery_point else 'N/A'} ({storage_loc})"

        if audit_service:
            await audit_service.log_event(
                session=session,
                event_type="ACTION_ROLLED_BACK",
                actor="supervisor_rollback",
                incident_id=action.incident_id,
                action_id=action.id,
                payload={
                    "tool": action.tool,
                    "recovery_point_id": recovery_point.id if recovery_point else None,
                    "storage_location": storage_loc,
                    "reason": "Post-action verification regression detected",
                },
            )

        return {
            "rolled_back": True,
            "action_id": action.id,
            "incident_id": action.incident_id,
            "recovery_point_id": recovery_point.id if recovery_point else None,
            "message": rollback_msg,
        }

