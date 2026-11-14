"""SQLAlchemy ORM model for Append-Only Cryptographic AuditRecords table."""

from datetime import datetime
from typing import Any, Dict, Optional
from sqlalchemy import JSON, DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column
from backend.app.db.base import Base


class AuditRecordModel(Base):
    """Cryptographic append-only audit record linked into a SHA-256 hash chain."""

    __tablename__ = "audit_records"

    seq: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=func.now(), nullable=False)
    actor: Mapped[str] = mapped_column(String(128), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    incident_id: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    action_id: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    payload: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    prev_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    hash: Mapped[str] = mapped_column(String(64), nullable=False)

