"""Isolated Action Executor.

Accepts only valid, HMAC-signed single-use ActionTickets.
Verifies pre-action recovery point availability for Level >= 2 actions
and executes simulated infrastructure remediation.
"""

from typing import Any, Dict, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.models.action import ActionModel
from backend.app.db.models.recovery import RecoveryPointModel
from backend.app.services.audit.hash_chain import AuditHashChainService
from supervisor.app.controls.emergency_stop import (
    EmergencyStopController,
    emergency_stop_controller,
)
from supervisor.app.signer.ticket_signer import ActionTicket, TicketSigner


class MissingRecoveryPointError(Exception):
    """Raised when execution of a Level >= 2 action is attempted without a verified recovery point."""
    pass


class ActionExecutionError(Exception):
    """Raised when action execution encounters an operational failure."""
    pass


class ActionExecutor:
    """Executes verified infrastructure remediations strictly through signed tickets."""

    def __init__(
        self,
        ticket_signer: Optional[TicketSigner] = None,
        stop_controller: Optional[EmergencyStopController] = None,
    ) -> None:
        self.ticket_signer = ticket_signer or TicketSigner()
        self.stop_controller = stop_controller or emergency_stop_controller

    async def execute_action(
        self,
        session: AsyncSession,
        ticket: ActionTicket,
        action: ActionModel,
        audit_service: Optional[AuditHashChainService] = None,
    ) -> Dict[str, Any]:
        """Verify ticket signature and pre-action recovery point, then execute remediation.

        Raises:
            EmergencyStopActiveError: If emergency stop killswitch is engaged.
            TicketSignerError: If ticket verification fails (tampering, replay, expiry).
            MissingRecoveryPointError: If Level >= 2 action lacks verified recovery point.
        """
        # 1. Assert emergency stops are clear
        self.stop_controller.assert_execution_permitted(ticket.incident_id)

        # 2. Verify and consume ticket (single-use + HMAC + parameters_hash check)
        self.ticket_signer.verify_and_consume_ticket(ticket, action.parameters)

        # 3. Verify pre-action recovery point for Level >= 2 (unless recovery_mechanism is NONE_DOCUMENTED)
        if action.risk_level >= 2 and str(action.recovery_mechanism).upper() not in ("NONE_DOCUMENTED", "NONE"):
            stmt = select(RecoveryPointModel).where(
                RecoveryPointModel.action_id == action.id,
                RecoveryPointModel.verified_restorable == True,
            )
            res = await session.execute(stmt)
            recovery_point = res.scalars().first()
            if not recovery_point:
                raise MissingRecoveryPointError(
                    f"Execution blocked: Action '{action.id}' (Risk Level {action.risk_level}) "
                    f"requires a verified pre-action recovery point before execution."
                )

        # 4. Execute simulated infrastructure remediation
        action.status = "EXECUTING"
        await session.flush()

        if audit_service:
            await audit_service.log_event(
                session=session,
                event_type="ACTION_EXECUTING",
                actor="supervisor_executor",
                incident_id=action.incident_id,
                action_id=action.id,
                payload={
                    "tool": action.tool,
                    "ticket_id": ticket.ticket_id,
                    "target_resources": action.target_resources,
                },
            )

        # Simulated execution output based on tool
        target_name = action.target_resources[0] if action.target_resources else "system"
        output_msg = f"Remediation tool '{action.tool}' executed successfully on target '{target_name}'."

        return {
            "executed": True,
            "tool": action.tool,
            "ticket_id": ticket.ticket_id,
            "target_resources": action.target_resources,
            "status": "COMPLETED",
            "telemetry": output_msg,
        }

