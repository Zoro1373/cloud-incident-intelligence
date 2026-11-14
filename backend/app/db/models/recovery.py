"""SQLAlchemy ORM model for RecoveryPoints table."""

from datetime import datetime
from typing import Optional
from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.db.base import Base


class RecoveryPointModel(Base):
    """Pre-action snapshot, state export, or backup point protecting remediation."""

    __tablename__ = "recovery_points"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)  # e.g., 'SNP-0812'
    action_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("actions.id", ondelete="CASCADE"), nullable=False
    )
    resource_id: Mapped[str] = mapped_column(String(255), nullable=False)
    recovery_type: Mapped[str] = mapped_column(String(32), nullable=False)
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=func.now())
    storage_location: Mapped[str] = mapped_column(Text, nullable=False)
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    verified_restorable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    restore_tested_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    action: Mapped["ActionModel"] = relationship("ActionModel", back_populates="recovery_points")

