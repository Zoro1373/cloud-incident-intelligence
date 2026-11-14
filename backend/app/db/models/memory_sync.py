"""SQLAlchemy ORM model for MemorySync tracking table."""

import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.db.base import Base


class MemorySyncModel(Base):
    """Tracks synchronization of incident knowledge into Hindsight memory banks."""

    __tablename__ = "memory_sync"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    incident_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False
    )
    bank: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="PENDING", nullable=False)
    retained_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    hindsight_operation_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)

    incident: Mapped["IncidentModel"] = relationship("IncidentModel", back_populates="memory_syncs")

