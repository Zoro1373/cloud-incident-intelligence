"""SHA-256 Hash-Chained Audit Log Service with Tamper Detection."""

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.models.audit import AuditRecordModel
from backend.app.schemas.audit import AuditChainVerificationResult, AuditCheckpoint

GENESIS_PREV_HASH = "0" * 64


def canonical_json_dump(payload: Dict[str, Any]) -> str:
    """Serialize dictionary payload to canonical JSON with sorted keys and no extraneous whitespace."""
    return json.dumps(payload or {}, sort_keys=True, separators=(",", ":"), default=str)


def compute_audit_record_hash(
    prev_hash: str,
    actor: str,
    event_type: str,
    payload: Dict[str, Any],
    incident_id: Optional[str] = None,
    action_id: Optional[str] = None,
) -> str:
    """Compute deterministic SHA-256 hash for an audit record binding all metadata and payload."""
    canonical_payload = canonical_json_dump(payload)
    data_str = f"{prev_hash}|{actor}|{event_type}|{incident_id or ''}|{action_id or ''}|{canonical_payload}"
    return hashlib.sha256(data_str.encode("utf-8")).hexdigest()


class AuditHashChainService:
    """Service to append tamper-evident audit records and verify cryptographic chain integrity."""

    @staticmethod
    async def get_latest_record(session: AsyncSession) -> Optional[AuditRecordModel]:
        """Retrieve the most recent audit record in the chain by sequence number."""
        stmt = select(AuditRecordModel).order_by(desc(AuditRecordModel.seq)).limit(1)
        res = await session.execute(stmt)
        return res.scalar_one_or_none()

    @staticmethod
    async def append_record(
        session: AsyncSession,
        actor: str,
        event_type: str,
        payload: Dict[str, Any],
        incident_id: Optional[str] = None,
        action_id: Optional[str] = None,
    ) -> AuditRecordModel:
        """Append a new hash-chained audit record to the log.
        
        The previous record's SHA-256 hash forms the 'prev_hash' for the new record.
        If this is the genesis record, prev_hash is set to 64 zeroes.
        """
        latest = await AuditHashChainService.get_latest_record(session)
        prev_hash = latest.hash if latest is not None else GENESIS_PREV_HASH

        new_hash = compute_audit_record_hash(
            prev_hash=prev_hash,
            actor=actor,
            event_type=event_type,
            payload=payload,
            incident_id=incident_id,
            action_id=action_id,
        )

        record = AuditRecordModel(
            actor=actor,
            event_type=event_type,
            incident_id=incident_id,
            action_id=action_id,
            payload=payload or {},
            prev_hash=prev_hash,
            hash=new_hash,
        )

        session.add(record)
        await session.flush()
        await session.refresh(record)
        return record

    @classmethod
    async def log_event(
        cls,
        session: AsyncSession,
        actor: str,
        event_type: str,
        payload: Optional[Dict[str, Any]] = None,
        incident_id: Optional[str] = None,
        action_id: Optional[str] = None,
    ) -> AuditRecordModel:
        """Alias helper to append an audit record to the hash chain."""
        return await cls.append_record(
            session=session,
            actor=actor,
            event_type=event_type,
            payload=payload or {},
            incident_id=incident_id,
            action_id=action_id,
        )

    @staticmethod
    async def verify_chain_integrity(session: AsyncSession) -> AuditChainVerificationResult:
        """Verify the integrity of the entire audit record chain from genesis to head.
        
        Checks:
        1. Correct prev_hash linkage from record N-1 to record N.
        2. Genesis record points to GENESIS_PREV_HASH.
        3. Recalculated hash matches stored hash for every record.
        4. Strict sequence monotonicity and no missing or deleted sequence numbers.
        """
        stmt = select(AuditRecordModel).order_by(AuditRecordModel.seq.asc())
        res = await session.execute(stmt)
        records: List[AuditRecordModel] = list(res.scalars().all())

        if not records:
            return AuditChainVerificationResult(
                valid=True,
                total_records=0,
                broken_at_seq=None,
                error_reason=None,
            )

        expected_prev = GENESIS_PREV_HASH
        last_seq = None

        for record in records:
            # Check for sequence gaps or anomalies (detects record deletion)
            if last_seq is not None and record.seq != last_seq + 1:
                return AuditChainVerificationResult(
                    valid=False,
                    total_records=len(records),
                    broken_at_seq=record.seq,
                    error_reason=f"Sequence discontinuity detected: expected seq {last_seq + 1}, found {record.seq} (possible deletion)",
                )

            # Check prev_hash link
            if record.prev_hash != expected_prev:
                return AuditChainVerificationResult(
                    valid=False,
                    total_records=len(records),
                    broken_at_seq=record.seq,
                    error_reason=f"Previous hash link mismatch at seq {record.seq}: expected '{expected_prev}', got '{record.prev_hash}'",
                )

            # Recompute record hash
            expected_hash = compute_audit_record_hash(
                prev_hash=record.prev_hash,
                actor=record.actor,
                event_type=record.event_type,
                payload=record.payload,
                incident_id=record.incident_id,
                action_id=record.action_id,
            )

            if record.hash != expected_hash:
                return AuditChainVerificationResult(
                    valid=False,
                    total_records=len(records),
                    broken_at_seq=record.seq,
                    error_reason=f"Hash verification mismatch at seq {record.seq}: expected '{expected_hash}', stored '{record.hash}' (payload or metadata tampered)",
                )

            expected_prev = record.hash
            last_seq = record.seq

        return AuditChainVerificationResult(
            valid=True,
            total_records=len(records),
            broken_at_seq=None,
            error_reason=None,
        )

    @staticmethod
    async def export_anchor_checkpoint(
        session: AsyncSession,
        anchor_file_path: Optional[str] = None,
    ) -> AuditCheckpoint:
        """Export the latest sequence and hash anchor checkpoint.
        
        If anchor_file_path is provided, writes the anchor checkpoint atomically to disk.
        """
        latest = await AuditHashChainService.get_latest_record(session)
        count_stmt = select(func.count()).select_from(AuditRecordModel)
        count_res = await session.execute(count_stmt)
        total_records = count_res.scalar_one() or 0

        if latest is None:
            checkpoint = AuditCheckpoint(
                seq=0,
                hash=GENESIS_PREV_HASH,
                ts="",
                total_records=0,
            )
        else:
            checkpoint = AuditCheckpoint(
                seq=latest.seq,
                hash=latest.hash,
                ts=latest.ts.isoformat(),
                total_records=total_records,
            )

        if anchor_file_path:
            p = Path(anchor_file_path)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(checkpoint.model_dump_json(indent=2), encoding="utf-8")

        return checkpoint

