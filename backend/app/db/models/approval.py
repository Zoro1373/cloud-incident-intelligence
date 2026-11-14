"""SQLAlchemy ORM model for Approvals table."""

from datetime import datetime
from typing import Any, Dict, Optional
from sqlalchemy import JSON, DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.db.base import Base


class ApprovalModel(Base):
    """Human approval record cryptographically bound to an action proposal."""

    __tablename__ = "approvals"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)  # e.g., 'APR-0045'
    action_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("actions.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=func.now())
    approver_user: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    decision: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)  # APPROVED, REJECTED, EXPIRED
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    parameters_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    additional_confirmation: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)

    action: Mapped["ActionModel"] = relationship("ActionModel", back_populates="approval")

