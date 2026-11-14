"""SQLAlchemy ORM model for Actions table."""

import uuid
from typing import Any, Dict, List, Optional
from sqlalchemy import JSON, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.db.base import Base


class ActionModel(Base):
    """An action proposal or remediation step evaluated by the Supervisor."""

    __tablename__ = "actions"

    id: Mapped[str] = mapped_column(
        String(32), primary_key=True, default=lambda: f"ACT-{uuid.uuid4().hex[:6].upper()}"
    )  # e.g., 'ACT-0102'
    incident_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False
    )
    proposed_by: Mapped[str] = mapped_column(String(16), nullable=False)  # Agent ID, e.g., A04
    tool: Mapped[str] = mapped_column(String(128), nullable=False)
    parameters: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    target_resources: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_refs: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    risk_level: Mapped[int] = mapped_column(Integer, nullable=False)  # 0..3
    idempotency_key: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    recovery_mechanism: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="PROPOSED", nullable=False)
    parameters_hash: Mapped[str] = mapped_column(String(64), nullable=False)

    incident: Mapped["IncidentModel"] = relationship("IncidentModel", back_populates="actions")
    approval: Mapped[Optional["ApprovalModel"]] = relationship(
        "ApprovalModel", back_populates="action", uselist=False, cascade="all, delete-orphan"
    )
    recovery_points: Mapped[List["RecoveryPointModel"]] = relationship(
        "RecoveryPointModel", back_populates="action", cascade="all, delete-orphan"
    )

