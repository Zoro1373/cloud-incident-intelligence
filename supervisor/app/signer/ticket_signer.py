"""Cryptographic Action Ticket Signer & Single-Use Verifier.

Issues HMAC-SHA256 signed ActionTickets bound to action_id, canonical parameters_hash,
and target_resources. Verifies single-use consumption to prevent replay attacks and
recomputes parameters_hash to eliminate TOCTOU parameter tampering.
"""

from datetime import datetime, timezone
import hashlib
import hmac
from typing import Any, Dict, List, Optional, Set
import uuid

from pydantic import BaseModel, ConfigDict, Field

from backend.app.core.config import settings
from backend.app.schemas.action import compute_canonical_parameters_hash


class ActionTicket(BaseModel):
    """Cryptographically signed single-use execution ticket issued by the Supervisor."""

    model_config = ConfigDict(from_attributes=True)

    ticket_id: str = Field(..., description="Unique ticket identifier, e.g. TKT-0042")
    action_id: str = Field(..., description="Target action identifier")
    incident_id: str = Field(..., description="Incident context identifier")
    tool: str = Field(..., description="Exact tool authorized to execute")
    parameters_hash: str = Field(..., description="Canonical SHA-256 hash of authorized parameters")
    target_resources: List[str] = Field(..., description="List of authorized target resources")
    issued_at: datetime = Field(..., description="Timestamp when ticket was issued")
    expires_at: datetime = Field(..., description="Expiration timestamp (short-lived validity)")
    signature: str = Field(..., description="HMAC-SHA256 signature computed with SUPERVISOR_SIGNING_KEY")


class TicketSignerError(Exception):
    """Base exception for ticket verification failures."""
    pass


class TicketSignatureError(TicketSignerError):
    """Raised when ticket signature is invalid or forged."""
    pass


class TicketExpiredError(TicketSignerError):
    """Raised when an action ticket has passed its expiration window."""
    pass


class TicketReplayError(TicketSignerError):
    """Raised when an already-consumed single-use ticket is presented again."""
    pass


class ParameterTamperingError(TicketSignerError):
    """Raised when actual parameters do not match the parameters_hash in the ticket."""
    pass


class TicketSigner:
    """Manages issuance and single-use verification of cryptographic ActionTickets."""

    def __init__(self, signing_key: Optional[str] = None) -> None:
        if signing_key:
            self._key = signing_key.encode("utf-8")
        else:
            try:
                self._key = settings.SUPERVISOR_SIGNING_KEY.get_secret_value().encode("utf-8")
            except Exception:
                self._key = b"supervisor-default-dev-signing-key-32chars!"

        self._consumed_tickets: Set[str] = set()

    def _canonical_payload(
        self,
        ticket_id: str,
        action_id: str,
        incident_id: str,
        tool: str,
        parameters_hash: str,
        target_resources: List[str],
        expires_timestamp: int,
    ) -> str:
        """Create deterministic payload string for HMAC computation."""
        sorted_targets = ",".join(sorted(target_resources))
        return (
            f"{ticket_id}|{action_id}|{incident_id}|{tool}|"
            f"{parameters_hash}|{sorted_targets}|{expires_timestamp}"
        )

    def _compute_signature(self, payload: str) -> str:
        """Compute HMAC-SHA256 hex digest over canonical payload."""
        return hmac.new(self._key, payload.encode("utf-8"), hashlib.sha256).hexdigest()

    def issue_ticket(
        self,
        action_id: str,
        incident_id: str,
        tool: str,
        parameters: Dict[str, Any],
        target_resources: List[str],
        validity_seconds: int = 300,
    ) -> ActionTicket:
        """Issue a signed, short-lived, single-use ActionTicket."""
        ticket_id = f"TKT-{uuid.uuid4().hex[:8].upper()}"
        parameters_hash = compute_canonical_parameters_hash(parameters)
        now = datetime.now(timezone.utc)
        expires_at = datetime.fromtimestamp(now.timestamp() + validity_seconds, tz=timezone.utc)

        payload = self._canonical_payload(
            ticket_id=ticket_id,
            action_id=action_id,
            incident_id=incident_id,
            tool=tool,
            parameters_hash=parameters_hash,
            target_resources=target_resources,
            expires_timestamp=int(expires_at.timestamp()),
        )
        signature = self._compute_signature(payload)

        return ActionTicket(
            ticket_id=ticket_id,
            action_id=action_id,
            incident_id=incident_id,
            tool=tool,
            parameters_hash=parameters_hash,
            target_resources=target_resources,
            issued_at=now,
            expires_at=expires_at,
            signature=signature,
        )

    def verify_and_consume_ticket(
        self,
        ticket: ActionTicket,
        actual_parameters: Dict[str, Any],
    ) -> bool:
        """Verify ticket signature, expiration, parameter hash, and consume single-use status.

        Raises:
            TicketReplayError: If ticket was already consumed.
            TicketExpiredError: If ticket expiration timestamp has passed.
            ParameterTamperingError: If actual parameters differ from the ticket's parameters_hash.
            TicketSignatureError: If HMAC signature does not match.
        """
        # 1. Anti-Replay Check
        if ticket.ticket_id in self._consumed_tickets:
            raise TicketReplayError(
                f"Ticket '{ticket.ticket_id}' has already been consumed (single-use constraint violated)"
            )

        # 2. Expiration Check
        now = datetime.now(timezone.utc)
        if now > ticket.expires_at:
            raise TicketExpiredError(
                f"Ticket '{ticket.ticket_id}' expired at {ticket.expires_at.isoformat()} (current: {now.isoformat()})"
            )

        # 3. Parameter Tampering (TOCTOU) Check
        actual_hash = compute_canonical_parameters_hash(actual_parameters)
        if actual_hash != ticket.parameters_hash:
            raise ParameterTamperingError(
                f"Parameter tampering detected! Actual parameters hash '{actual_hash}' "
                f"does not match ticket parameters hash '{ticket.parameters_hash}'"
            )

        # 4. Cryptographic Signature Verification
        payload = self._canonical_payload(
            ticket_id=ticket.ticket_id,
            action_id=ticket.action_id,
            incident_id=ticket.incident_id,
            tool=ticket.tool,
            parameters_hash=ticket.parameters_hash,
            target_resources=ticket.target_resources,
            expires_timestamp=int(ticket.expires_at.timestamp()),
        )
        expected_sig = self._compute_signature(payload)

        if not hmac.compare_digest(expected_sig, ticket.signature):
            raise TicketSignatureError(
                f"Invalid or forged HMAC signature for ticket '{ticket.ticket_id}'"
            )

        # 5. Consume Ticket
        self._consumed_tickets.add(ticket.ticket_id)
        return True

    def reset_consumed(self) -> None:
        """Reset consumed tickets registry (used for test isolation)."""
        self._consumed_tickets.clear()

