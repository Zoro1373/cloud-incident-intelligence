"""Pydantic v2 Wire Schemas for Phase 7 Advanced Reliability & Chaos Engineering Features (T-016, T-029)."""

from typing import List, Literal, Optional
from pydantic import BaseModel, Field


class MetricSample(BaseModel):
    """A single time-series observation ordered relative to now."""

    timestamp_minutes_ago: float = Field(..., ge=0.0, description="Minutes elapsed since sample was recorded")
    value: float = Field(..., description="Observed metric value")


class PredictiveCheckRequest(BaseModel):
    """Request payload for linear trend & threshold failure prediction."""

    service: str = Field(..., min_length=1)
    metric_name: str = Field(..., min_length=1)
    threshold: float
    samples: List[MetricSample] = Field(..., min_length=2)
    environment: str = Field(default="prod")


class PredictiveAlertResponse(BaseModel):
    """Predictive failure assessment and Hindsight-backed preventive recommendation."""

    service: str
    metric_name: str
    current_value: float
    threshold: float
    slope_per_minute: float
    minutes_to_threshold: Optional[float] = None
    risk_level: Literal["NORMAL", "ELEVATED", "IMMINENT_FAILURE"]
    predicted_category: str
    hindsight_preventive_matches: List[str] = Field(default_factory=list)
    recommended_preventive_action: str


class ReplayStepSchema(BaseModel):
    """Single chronological event replayed from the cryptographic audit trail."""

    step_index: int
    timestamp: str
    actor: str
    event_type: str
    summary: str


class IncidentReplayResponse(BaseModel):
    """Replayed audit timeline and Hindsight memory evolution comparison."""

    incident_id: str
    original_state: str
    original_knowledge_class: Optional[str] = None
    replayed_knowledge_class: str
    total_audit_steps: int
    steps: List[ReplayStepSchema] = Field(default_factory=list)
    memory_evolution_note: str


class FailureSimulationRequest(BaseModel):
    """Safe fault injection request for non-production simulator environments."""

    scenario_key: Literal[
        "db_pool_exhaustion",
        "k8s_oom_crashloop",
        "cascading_retry_storm",
        "dns_route_blackhole",
        "disk_exhaustion",
        "failed_remediation_regression",
    ]
    environment: str = Field(default="dev")
    trigger_incident: bool = Field(default=True)


class FailureSimulationResponse(BaseModel):
    """Result of executing a safe chaos fault simulation."""

    simulation_id: str
    scenario_key: str
    injected_fault_summary: str
    created_incident_id: Optional[str] = None
    incident_state: Optional[str] = None
    knowledge_class: Optional[str] = None
    assigned_agents: List[str] = Field(default_factory=list)


class AgentBehaviorMetric(BaseModel):
    """Per-agent reliability, confidence, and drift telemetry."""

    agent_id: str
    total_reports: int
    completed_reports: int
    failed_reports: int
    failure_rate: float
    avg_confidence: float
    drift_status: Literal["HEALTHY", "WATCH", "DRIFT_DETECTED"]
    anomaly_notes: List[str] = Field(default_factory=list)


class AgentBehaviorReportResponse(BaseModel):
    """Fleet-wide specialist behavior and drift summary."""

    evaluated_agents: int
    overall_fleet_health: Literal["HEALTHY", "DEGRADED"]
    agents: List[AgentBehaviorMetric] = Field(default_factory=list)


class SLADowntimeEstimateResponse(BaseModel):
    """Downtime estimation and monthly SLO error-budget impact assessment."""

    incident_id: str
    service: str
    severity: str
    slo_target_pct: float
    monthly_error_budget_minutes: float
    estimated_downtime_minutes: float
    error_budget_consumed_pct: float
    sla_breach_risk: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    breach_imminent: bool
    mitigation_recommendation: str
