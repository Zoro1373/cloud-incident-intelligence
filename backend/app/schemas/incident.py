"""Pydantic v2 Wire Schemas for Incidents."""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class IncidentSource(str, Enum):
    ALERT = "ALERT"
    ENGINEER = "ENGINEER"
    PREDICTION = "PREDICTION"


class IncidentSeverity(str, Enum):
    SEV1 = "SEV1"
    SEV2 = "SEV2"
    SEV3 = "SEV3"
    SEV4 = "SEV4"


class IncidentState(str, Enum):
    RECEIVED = "RECEIVED"
    CLASSIFIED = "CLASSIFIED"
    INVESTIGATING = "INVESTIGATING"
    ASSESSED = "ASSESSED"
    PROPOSED = "PROPOSED"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    EXECUTING = "EXECUTING"
    VERIFYING = "VERIFYING"
    ROLLING_BACK = "ROLLING_BACK"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"
    ESCALATED = "ESCALATED"
    HALTED = "HALTED"


class KnowledgeClass(str, Enum):
    KNOWN = "KNOWN"
    RELATED = "RELATED"
    UNKNOWN = "UNKNOWN"


class RootCauseStatus(str, Enum):
    UNKNOWN = "UNKNOWN"
    SUSPECTED = "SUSPECTED"
    CONFIRMED = "CONFIRMED"


class VerificationStatus(str, Enum):
    NOT_RUN = "NOT_RUN"
    PASSED = "PASSED"
    FAILED = "FAILED"


class IncidentCreateRequest(BaseModel):
    """Payload to create an incident via human submission or external webhook."""

    title: str = Field(..., min_length=3, max_length=255)
    description: str
    cloud_provider: str = Field(default="k8s-sim")
    service: str = Field(..., min_length=1)
    environment: str = Field(default="dev")
    severity_hint: IncidentSeverity = Field(default=IncidentSeverity.SEV3)
    categories: List[str] = Field(default_factory=list)


class IncidentResponse(BaseModel):
    """Full incident details returned across GET endpoints."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    created_at: datetime
    updated_at: datetime
    source: IncidentSource
    title: str
    description: str
    cloud_provider: str
    service: str
    environment: str
    categories: List[str]
    severity: IncidentSeverity
    state: IncidentState
    knowledge_class: Optional[KnowledgeClass] = None
    knowledge_signals: Optional[Dict[str, Any]] = None
    symptoms: List[str] = Field(default_factory=list)
    root_cause_status: RootCauseStatus
    root_cause_summary: Optional[str] = None
    resolution_summary: Optional[str] = None
    verification_status: VerificationStatus
    human_confirmation: Optional[Dict[str, Any]] = None


class ConfirmResolutionRequest(BaseModel):
    """Human confirmation payload for root cause & remediation sign-off."""

    notes: str = Field(default="", description="Sign-off notes by human engineer")
    root_cause_status: RootCauseStatus = Field(default=RootCauseStatus.CONFIRMED)


class ConsolidatedAssessment(BaseModel):
    """Orchestrator synthesized assessment combining all specialist findings."""

    incident_id: str
    ranked_causes: List[Dict[str, Any]] = Field(default_factory=list)
    conflicts: List[Dict[str, Any]] = Field(default_factory=list)
    remediation_plan: List[Dict[str, Any]] = Field(default_factory=list)

