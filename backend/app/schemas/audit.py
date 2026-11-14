"""Audit wire schemas and verification models."""

from datetime import datetime
from typing import Any, Dict, Optional
from pydantic import BaseModel, ConfigDict, Field


class AuditRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    seq: int
    ts: datetime
    actor: str
    event_type: str
    incident_id: Optional[str] = None
    action_id: Optional[str] = None
    payload: Dict[str, Any] = Field(default_factory=dict)
    prev_hash: str
    hash: str


class AuditChainVerificationResult(BaseModel):
    valid: bool
    total_records: int
    broken_at_seq: Optional[int] = None
    error_reason: Optional[str] = None
    anchor_checkpoint: Optional[Dict[str, Any]] = None


class AuditCheckpoint(BaseModel):
    seq: int
    hash: str
    ts: str
    total_records: int

