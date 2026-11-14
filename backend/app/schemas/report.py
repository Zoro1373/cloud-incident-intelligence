"""Pydantic v2 Wire Schemas for Specialist Reports & Findings."""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class FindingKind(str, Enum):
    CONFIRMED_FACT = "CONFIRMED_FACT"
    SUSPECTED_CAUSE = "SUSPECTED_CAUSE"
    AI_HYPOTHESIS = "AI_HYPOTHESIS"


class ReportStatus(str, Enum):
    COMPLETE = "COMPLETE"
    PARTIAL = "PARTIAL"
    FAILED = "FAILED"


class EvidenceItem(BaseModel):
    """Evidence excerpt returned from a diagnostic tool call."""

    tool_call_id: str
    excerpt_sha256: str
    excerpt: str


class FindingSchema(BaseModel):
    """Atomic finding schema inside an agent report."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    agent_id: str
    kind: FindingKind
    statement: str
    evidence: List[EvidenceItem] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)
    time_range: Optional[Dict[str, Any]] = None
    disproved_by: Optional[str] = None


class HypothesisSchema(BaseModel):
    """Working hypothesis proposed by an agent."""

    statement: str
    confidence: float = Field(ge=0.0, le=1.0)
    would_be_disproved_by: str


class AgentReportSchema(BaseModel):
    """Structured report produced by an individual specialist agent."""

    model_config = ConfigDict(from_attributes=True)

    schema_version: str = "1.0"
    incident_id: str
    agent_id: str
    status: ReportStatus
    findings: List[FindingSchema] = Field(default_factory=list)
    hypotheses: List[HypothesisSchema] = Field(default_factory=list)
    proposed_actions: List[Dict[str, Any]] = Field(default_factory=list)
    could_not_verify: List[str] = Field(default_factory=list)
    memory_candidates: List[Dict[str, Any]] = Field(default_factory=list)
    created_at: Optional[datetime] = None


class InvestigationTaskSchema(BaseModel):
    """Delegated task payload dispatched from Orchestrator to a Specialist."""

    incident_id: str
    category_hints: List[str] = Field(default_factory=list)
    time_window: Optional[Dict[str, Any]] = None
    affected_resources: List[str] = Field(default_factory=list)
    recalled_context: List[Dict[str, Any]] = Field(default_factory=list)
    constraints: Optional[Dict[str, Any]] = None

