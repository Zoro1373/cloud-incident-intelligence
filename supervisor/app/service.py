"""Supervisor Orchestration Service.

Integrates deterministic risk policy evaluation, approval lifecycle management,
pre-action snapshots, cryptographic ticket signing, execution, verification, and rollbacks.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.models.action import ActionModel
from backend.app.db.models.approval import ApprovalModel
from backend.app.db.models.incident import IncidentModel
from backend.app.services.audit.hash_chain import AuditHashChainService
from supervisor.app.controls.emergency_stop import (
    EmergencyStopController,
    emergency_stop_controller,
)
from supervisor.app.executor.runner import ActionExecutor
from supervisor.app.policy.table import evaluate_deterministic_risk_level
from supervisor.app.policy.validator import ProposalValidator
from supervisor.app.signer.ticket_signer import ActionTicket, TicketSigner
from supervisor.app.snapshot.manager import SnapshotRecoveryManager
from supervisor.app.verifier.recovery_check import RecoveryVerificationEngine


class SupervisorServiceError(Exception):
    """Base exception for supervisor service errors."""
    pass


class ApprovalExpiredError(SupervisorServiceError):
    """Raised when an approval decision is attempted on an expired approval request."""
    pass


class PermissionDeniedError(SupervisorServiceError):
    """Raised when the approver's role is insufficient for the action's risk level."""
    pass


class ParameterHashMismatchError(SupervisorServiceError):
    """Raised when parameters_hash does not match the bound approval request (TOCTOU)."""
    pass


class L3ConfirmationError(SupervisorServiceError):
    """Raised when Level 3 typed confirmation of target resource is missing or incorrect."""
    pass


class SupervisorService:
    """Independent Safety, Policy, and Recovery Supervisor Service."""

    def __init__(
        self,
        ticket_signer: Optional[TicketSigner] = None,
        stop_controller: Optional[EmergencyStopController] = None,
        audit_service: Optional[AuditHashChainService] = None,
    ) -> None:
        self.ticket_signer = ticket_signer or TicketSigner()
        self.stop_controller = stop_controller or emergency_stop_controller
        self.audit_service = audit_service or AuditHashChainService()
        self.executor = ActionExecutor(ticket_signer=self.ticket_signer, stop_controller=self.stop_controller)

    async def evaluate_and_register_proposal(
        self,
        session: AsyncSession,
        action: ActionModel,
        environment: str = "dev",
    ) -> Dict[str, Any]:
        """Validate proposal, determine deterministic risk level, and route to approval or auto-execution."""
        # 1. Structural and injection validation
        ProposalValidator.validate_proposal(
            tool=action.tool,
            parameters=action.parameters,
            target_resources=action.target_resources,
            idempotency_key=action.idempotency_key,
        )

        # 2. Deterministic risk level evaluation (policy table cannot be downgraded)
        risk_level = evaluate_deterministic_risk_level(
            tool_name=action.tool,
            proposed_risk_level=action.risk_level,
            recovery_mechanism=action.recovery_mechanism,
            environment=environment,
        )
        action.risk_level = risk_level

        # 3. Handle Risk Level 0 (Diagnostic) or Auto-Approved Level 1 in non-prod
        if risk_level == 1 and environment.lower() in ("dev", "staging"):
            action.status = "AUTO_APPROVED"
            await session.flush()

            await self.audit_service.log_event(
                session=session,
                event_type="ACTION_AUTO_APPROVED_L1",
                actor="supervisor_policy",
                incident_id=action.incident_id,
                action_id=action.id,
                payload={"tool": action.tool, "risk_level": 1, "environment": environment},
            )

            # Issue ticket and execute
            ticket = self.ticket_signer.issue_ticket(
                action_id=action.id,
                incident_id=action.incident_id,
                tool=action.tool,
                parameters=action.parameters,
                target_resources=action.target_resources,
            )

            exec_res = await self.executor.execute_action(
                session=session,
                ticket=ticket,
                action=action,
                audit_service=self.audit_service,
            )

            verify_res = await RecoveryVerificationEngine.verify_and_resolve(
                session=session,
                action=action,
                recovery_point=None,
                audit_service=self.audit_service,
            )

            return {
                "action_id": action.id,
                "risk_level": 1,
                "status": action.status,
                "auto_approved": True,
                "execution": exec_res,
                "verification": verify_res,
            }

        # 4. Handle Risk Level 2 and Level 3: Requires Human Approval
        action.status = "AWAITING_APPROVAL"

        # Update incident lifecycle state
        inc_stmt = select(IncidentModel).where(IncidentModel.id == action.incident_id)
        inc_res = await session.execute(inc_stmt)
        incident = inc_res.scalars().first()
        if incident:
            incident.state = "AWAITING_APPROVAL"

        # Create ApprovalModel
        approval_id = f"APR-{uuid.uuid4().hex[:6].upper()}"
        validity_minutes = 10 if risk_level == 3 else 15
        now = datetime.now(timezone.utc)
        expires_at = datetime.fromtimestamp(now.timestamp() + (validity_minutes * 60), tz=timezone.utc)

        approval = ApprovalModel(
            id=approval_id,
            action_id=action.id,
            requested_at=now,
            parameters_hash=action.parameters_hash,
            expires_at=expires_at,
        )
        session.add(approval)
        await session.flush()

        await self.audit_service.log_event(
            session=session,
            event_type="APPROVAL_REQUESTED",
            actor="supervisor",
            incident_id=action.incident_id,
            action_id=action.id,
            payload={
                "approval_id": approval_id,
                "risk_level": risk_level,
                "expires_at": expires_at.isoformat(),
                "parameters_hash": action.parameters_hash,
            },
        )

        return {
            "action_id": action.id,
            "risk_level": risk_level,
            "status": "AWAITING_APPROVAL",
            "approval_id": approval_id,
            "expires_at": expires_at.isoformat(),
        }

    async def handle_approval_decision(
        self,
        session: AsyncSession,
        approval_id: str,
        decision: str,
        approver_user: str,
        user_role: str,
        parameters_hash: str,
        comment: Optional[str] = None,
        additional_confirmation: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Process a human decision on an approval request, verifying roles, expiration, and TOCTOU hash."""
        # 1. Fetch approval and related action
        stmt = select(ApprovalModel).where(ApprovalModel.id == approval_id)
        res = await session.execute(stmt)
        approval = res.scalars().first()
        if not approval:
            raise SupervisorServiceError(f"Approval request '{approval_id}' not found")

        act_stmt = select(ActionModel).where(ActionModel.id == approval.action_id)
        act_res = await session.execute(act_stmt)
        action = act_res.scalars().first()
        if not action:
            raise SupervisorServiceError(f"Action '{approval.action_id}' for approval '{approval_id}' not found")

        inc_stmt = select(IncidentModel).where(IncidentModel.id == action.incident_id)
        inc_res = await session.execute(inc_stmt)
        incident = inc_res.scalars().first()

        now = datetime.now(timezone.utc)

        if approval.decision in ("APPROVED", "REJECTED", "EXPIRED"):
            raise SupervisorServiceError(
                f"Approval '{approval_id}' was already finalized with decision '{approval.decision}'"
            )

        # 2. Expiration Check
        # Ensure approval.expires_at is timezone-aware
        exp = approval.expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)

        if now > exp:
            approval.decision = "EXPIRED"
            approval.decided_at = now
            action.status = "DENIED"
            if incident:
                incident.state = "ESCALATED"
            await session.flush()

            await self.audit_service.log_event(
                session=session,
                event_type="APPROVAL_EXPIRED_ESCALATED",
                actor=approver_user,
                incident_id=action.incident_id,
                action_id=action.id,
                payload={
                    "approval_id": approval_id,
                    "expired_at": exp.isoformat(),
                    "attempted_at": now.isoformat(),
                },
            )
            raise ApprovalExpiredError(
                f"Approval '{approval_id}' expired at {exp.isoformat()}; action denied and incident escalated"
            )

        # 3. RBAC Role Verification per Risk Level
        if action.risk_level == 3 and user_role not in ("security_approver", "admin"):
            raise PermissionDeniedError(
                f"Risk Level 3 actions require 'security_approver' or 'admin' role (user has '{user_role}')"
            )

        if action.risk_level == 2 and user_role not in ("engineer", "security_approver", "admin"):
            raise PermissionDeniedError(
                f"Risk Level 2 actions require 'engineer' or higher role (user has '{user_role}')"
            )

        # 4. Parameters Hash (TOCTOU) Validation
        if parameters_hash != approval.parameters_hash:
            raise ParameterHashMismatchError(
                f"Supplied parameters_hash '{parameters_hash}' does not match bound approval hash '{approval.parameters_hash}'"
            )

        # 5. Risk Level 3 Typed Target Resource Safeguard
        if action.risk_level == 3 and decision.upper() == "APPROVED":
            confirmed_resource = None
            if additional_confirmation and isinstance(additional_confirmation, dict):
                confirmed_resource = additional_confirmation.get("confirmed_target_resource")

            expected_resource = action.target_resources[0] if action.target_resources else None
            if not confirmed_resource or confirmed_resource != expected_resource:
                raise L3ConfirmationError(
                    f"Risk Level 3 approval requires explicit typed target confirmation matching '{expected_resource}'"
                )

        # 6. Process Rejection
        decision_upper = decision.upper()
        approval.decided_at = now
        approval.approver_user = approver_user
        approval.comment = comment
        approval.additional_confirmation = additional_confirmation

        if decision_upper == "REJECTED":
            approval.decision = "REJECTED"
            action.status = "DENIED"
            if incident:
                incident.state = "ESCALATED"
            await session.flush()

            await self.audit_service.log_event(
                session=session,
                event_type="ACTION_REJECTED",
                actor=approver_user,
                incident_id=action.incident_id,
                action_id=action.id,
                payload={"approval_id": approval_id, "comment": comment},
            )

            return {
                "approval_id": approval_id,
                "incident_id": action.incident_id,
                "decision": "REJECTED",
                "action_id": action.id,
                "action_status": "DENIED",
                "incident_state": "ESCALATED",
            }

        # 7. Process Approval
        approval.decision = "APPROVED"
        action.status = "APPROVED"
        if incident:
            incident.state = "APPROVED"
        await session.flush()

        await self.audit_service.log_event(
            session=session,
            event_type="ACTION_APPROVED",
            actor=approver_user,
            incident_id=action.incident_id,
            action_id=action.id,
            payload={"approval_id": approval_id, "approver": approver_user, "comment": comment},
        )

        # 8. Pre-action Snapshot Capture (for Level >= 2 actions with recoverable mechanisms)
        recovery_point = None
        if action.risk_level >= 2 and str(action.recovery_mechanism).upper() not in ("NONE_DOCUMENTED", "NONE"):
            recovery_point = await SnapshotRecoveryManager.capture_pre_action_recovery_point(
                session=session,
                action=action,
                audit_service=self.audit_service,
            )

        # 9. Issue HMAC Signed Ticket
        ticket = self.ticket_signer.issue_ticket(
            action_id=action.id,
            incident_id=action.incident_id,
            tool=action.tool,
            parameters=action.parameters,
            target_resources=action.target_resources,
        )

        # 10. Execute Remediating Action
        exec_res = await self.executor.execute_action(
            session=session,
            ticket=ticket,
            action=action,
            audit_service=self.audit_service,
        )

        # 11. Post-Action Recovery Verification & Rollback
        verify_res = await RecoveryVerificationEngine.verify_and_resolve(
            session=session,
            action=action,
            recovery_point=recovery_point,
            audit_service=self.audit_service,
        )

        return {
            "approval_id": approval_id,
            "incident_id": action.incident_id,
            "decision": "APPROVED",
            "action_id": action.id,
            "action_status": action.status,
            "incident_state": incident.state if incident else "UNKNOWN",
            "recovery_point_id": recovery_point.id if recovery_point else None,
            "execution": exec_res,
            "verification": verify_res,
        }

