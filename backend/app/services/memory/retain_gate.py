"""Retain Gate and Precondition Validation for Hindsight Memory.

Enforces strict boundaries ensuring only closed, verified, and human-confirmed
incident resolutions are ever stored into the verified memory bank (iir-verified).
"""

from typing import Dict, Optional, Set, Tuple
from backend.app.schemas.memory import IncidentMemoryRecord


class MemoryRetentionError(Exception):
    """Base exception for memory retention rejections."""

    pass


class UnverifiedMemoryRetentionError(MemoryRetentionError):
    """Raised when an incident fails criteria for retention in the verified bank."""

    pass


class RetainGate:
    """Gatekeeper enforcing quality and verification criteria for memory retention."""

    def __init__(self) -> None:
        # Cache of content SHA-256 hashes to existing operation IDs for deduplication
        self._retained_hashes: Dict[str, str] = {}
        self._seen_incident_ids: Set[str] = set()

    def validate_for_verified_bank(self, record: IncidentMemoryRecord) -> None:
        """Validate that an incident record meets all criteria for iir-verified bank.

        Criteria:
        1. Incident state must be strictly CLOSED.
        2. Recovery verification_status must be strictly PASSED.
        3. Human confirmation must be present (user, timestamp, notes).
        """
        # 1. State check
        if record.state.upper() != "CLOSED":
            raise UnverifiedMemoryRetentionError(
                f"Incident '{record.incident_id}' cannot be retained in verified bank: "
                f"state is '{record.state}' (must be 'CLOSED')."
            )

        # 2. Verification status check
        if record.verification_status.upper() != "PASSED":
            raise UnverifiedMemoryRetentionError(
                f"Incident '{record.incident_id}' cannot be retained in verified bank: "
                f"verification_status is '{record.verification_status}' (must be 'PASSED')."
            )

        # 3. Human confirmation check
        if record.human_confirmation is None:
            raise UnverifiedMemoryRetentionError(
                f"Incident '{record.incident_id}' cannot be retained in verified bank: "
                f"missing mandatory human confirmation record."
            )

    def is_duplicate(self, content_sha256: str) -> Tuple[bool, Optional[str]]:
        """Check if identical incident content has already been retained."""
        if content_sha256 in self._retained_hashes:
            return True, self._retained_hashes[content_sha256]
        return False, None

    def record_retention(self, content_sha256: str, operation_id: str, incident_id: Optional[str] = None) -> None:
        """Record a successful retention operation for deduplication."""
        self._retained_hashes[content_sha256] = operation_id
        if incident_id:
            self._seen_incident_ids.add(incident_id)

    def clear(self) -> None:
        """Clear cached retention hashes."""
        self._retained_hashes.clear()
        self._seen_incident_ids.clear()

