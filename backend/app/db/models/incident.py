"""SQLAlchemy ORM model for Incidents table."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from sqlalchemy import JSON, DateTime, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.db.base import Base


class IncidentModel(Base):
    """System of record representation of an infrastructure incident."""

    __tablename__ = "incidents"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)  # e.g., 'INC-2026-0042'
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=func.now(), onupdate=func.now()
    )
    source: Mapped[str] = mapped_column(String(32), nullable=False)  # ALERT, ENGINEER, PREDICTION
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    cloud_provider: Mapped[str] = mapped_column(String(64), nullable=False)
    service: Mapped[str] = mapped_column(String(128), nullable=False)
    environment: Mapped[str] = mapped_column(String(64), nullable=False)
    categories: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)  # SEV1..SEV4
    state: Mapped[str] = mapped_column(String(32), default="RECEIVED", nullable=False)
    knowledge_class: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    knowledge_signals: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    symptoms: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    root_cause_status: Mapped[str] = mapped_column(String(32), default="UNKNOWN", nullable=False)
    root_cause_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    resolution_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    verification_status: Mapped[str] = mapped_column(String(32), default="NOT_RUN", nullable=False)
    human_confirmation: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)

    # Relationships
    findings: Mapped[List["FindingModel"]] = relationship(
        "FindingModel", back_populates="incident", cascade="all, delete-orphan"
    )
    agent_reports: Mapped[List["AgentReportModel"]] = relationship(
        "AgentReportModel", back_populates="incident", cascade="all, delete-orphan"
    )
    actions: Mapped[List["ActionModel"]] = relationship(
        "ActionModel", back_populates="incident", cascade="all, delete-orphan"
    )
    memory_syncs: Mapped[List["MemorySyncModel"]] = relationship(
        "MemorySyncModel", back_populates="incident", cascade="all, delete-orphan"
    )

