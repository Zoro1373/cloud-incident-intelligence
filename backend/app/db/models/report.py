"""SQLAlchemy ORM models for Findings and AgentReports tables."""

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional
from sqlalchemy import JSON, DateTime, Float, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.db.base import Base


class FindingModel(Base):
    """An atomic diagnostic finding produced by a specialist agent."""

    __tablename__ = "findings"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)  # e.g., 'FND-0193'
    incident_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False
    )
    agent_id: Mapped[str] = mapped_column(String(16), nullable=False)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)  # CONFIRMED_FACT, SUSPECTED_CAUSE, AI_HYPOTHESIS
    statement: Mapped[str] = mapped_column(Text, nullable=False)
    evidence: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    time_range: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    disproved_by: Mapped[Optional[str]] = mapped_column(
        String(32), ForeignKey("findings.id"), nullable=True
    )

    incident: Mapped["IncidentModel"] = relationship("IncidentModel", back_populates="findings")


class AgentReportModel(Base):
    """Structured diagnostic report compiled by a specialist agent for an incident."""

    __tablename__ = "agent_reports"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    incident_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False
    )
    agent_id: Mapped[str] = mapped_column(String(16), nullable=False)
    schema_version: Mapped[str] = mapped_column(String(16), default="1.0", nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)  # COMPLETE, PARTIAL, FAILED
    hypotheses: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    could_not_verify: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    memory_candidates: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=func.now())

    incident: Mapped["IncidentModel"] = relationship("IncidentModel", back_populates="agent_reports")

