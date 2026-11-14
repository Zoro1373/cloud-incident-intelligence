"""Intelligence schemas for root-cause correlation, knowledge bus, runbooks, impact analysis, and post-mortems."""

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class CausalNodeSchema(BaseModel):
    """A node in the incident root-cause causal chain."""

    node_id: str = Field(description="Unique node identifier, e.g., NODE-01 or FND-0193")
    agent_id: str = Field(description="Diagnostic agent that produced the finding, e.g., A03, A05, A09")
    service: str = Field(description="Affected cloud service or component")
    role: Literal["ROOT_CAUSE", "PROPAGATION_HOP", "SURFACE_SYMPTOM"] = Field(
        description="Role of this finding in the causal propagation hierarchy"
    )
    statement: str = Field(description="Diagnostic assertion or finding summary")
    confidence: float = Field(ge=0.0, le=1.0, description="Confidence score from 0.0 to 1.0")
    evidence_refs: List[str] = Field(default_factory=list, description="IDs of supporting evidence items")


class RootCauseCorrelationResult(BaseModel):
    """Synthesized root-cause correlation and causal graph."""

    incident_id: str = Field(description="Incident identifier, e.g., INC-2026-0042")
    knowledge_class: str = Field(description="Incident knowledge class: KNOWN, RELATED, or UNKNOWN")
    primary_root_cause: str = Field(description="Identified primary root cause statement")
    root_cause_agent: str = Field(description="Agent that identified primary root cause")
    overall_confidence: float = Field(ge=0.0, le=1.0, description="Confidence in correlation")
    causal_chain: List[CausalNodeSchema] = Field(
        default_factory=list, description="Hierarchical causal chain from root cause to surface symptom"
    )
    inter_agent_conflicts: List[str] = Field(
        default_factory=list, description="Conflicting hypotheses detected between agents"
    )
    hindsight_refl_synthesis: Optional[str] = Field(
        default=None, description="Synthesis from Hindsight Reflect across historical incidents"
    )
    known_anti_patterns: List[str] = Field(
        default_factory=list, description="Known anti-patterns and failed attempts from persistent memory"
    )


class CrossAgentInsightSchema(BaseModel):
    """Insight shared across specialist agents via the knowledge bus."""

    insight_id: str = Field(description="Unique insight identifier, e.g., INS-0012")
    incident_id: str = Field(description="Incident identifier")
    source_agent_id: str = Field(description="Publishing agent ID, e.g., A05")
    target_agent_ids: List[str] = Field(description="Target agents, e.g., ['A03', 'A09'] or ['ALL']")
    service: str = Field(description="Associated service name")
    category: str = Field(description="Domain category, e.g., database, config, network")
    summary: str = Field(description="Core insight summary")
    provenance: Literal["VERIFIED", "UNVERIFIED"] = Field(
        default="UNVERIFIED", description="Verification label from Hindsight memory bank origin"
    )
    created_at: str = Field(description="ISO 8601 timestamp of publication")


class RunbookStepSchema(BaseModel):
    """An individual actionable step within an intelligent runbook."""

    step_number: int = Field(ge=1, description="Sequential step index")
    phase: Literal["PRE_FLIGHT", "DIAGNOSIS", "REMEDIATION", "VERIFICATION", "ROLLBACK"] = Field(
        description="Runbook execution phase"
    )
    title: str = Field(description="Actionable title for the step")
    command_or_tool: str = Field(description="Diagnostic or remediation tool command")
    risk_level: int = Field(ge=0, le=3, description="Deterministic risk level 0..3")
    requires_approval: bool = Field(description="Whether Level 2 or 3 human approval is required")
    expected_outcome: str = Field(description="Expected verification outcome or healthy state")


class GeneratedRunbookResponse(BaseModel):
    """Executable and human-readable intelligent runbook generated for an incident."""

    incident_id: str = Field(description="Incident identifier")
    title: str = Field(description="Runbook title")
    service: str = Field(description="Target service")
    knowledge_class: str = Field(description="Incident knowledge class")
    provenance_warning: Optional[str] = Field(
        default=None, description="Warning if runbook relies on unverified hypotheses or unknown incident"
    )
    do_not_execute_warnings: List[str] = Field(
        default_factory=list, description="Explicit anti-pattern warnings of failed solutions"
    )
    steps: List[RunbookStepSchema] = Field(default_factory=list, description="Ordered execution steps")
    markdown_content: str = Field(description="Complete GitHub-flavored Markdown runbook document")


class ChangeImpactReport(BaseModel):
    """Change impact and blast-radius evaluation for proposed remediations and recent changes."""

    incident_id: str = Field(description="Incident identifier")
    service: str = Field(description="Primary affected service")
    detected_changes: List[str] = Field(
        default_factory=list, description="Recent deployments or configuration changes detected"
    )
    directly_affected_services: List[str] = Field(
        default_factory=list, description="Services directly impacted by the change or incident"
    )
    downstream_blast_radius: List[str] = Field(
        default_factory=list, description="Downstream services in the dependency graph at risk"
    )
    blast_radius_score: float = Field(
        ge=0.0, le=1.0, description="Estimated blast radius score from 0.0 (isolated) to 1.0 (system-wide)"
    )
    sla_breach_risk: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"] = Field(
        description="Assessed risk of customer-facing SLA breach"
    )
    recommended_safeguards: List[str] = Field(
        default_factory=list, description="Mandatory pre-action safeguards (e.g. snapshots, approval role)"
    )


class TimelineEventSchema(BaseModel):
    """Chronological event in the incident audit trail."""

    seq: int = Field(description="Audit record sequence number")
    timestamp: str = Field(description="ISO 8601 timestamp")
    actor: str = Field(description="User, agent, or system component")
    event_type: str = Field(description="Audit event identifier")
    summary: str = Field(description="Human-readable event summary")


class PostMortemResponse(BaseModel):
    """Automated blameless post-mortem report (T-023)."""

    incident_id: str = Field(description="Incident identifier")
    title: str = Field(description="Incident title")
    service: str = Field(description="Affected service")
    severity: str = Field(description="Incident severity SEV1..SEV4")
    state: str = Field(description="Final incident state")
    knowledge_class: str = Field(description="Knowledge classification (KNOWN, RELATED, UNKNOWN)")
    root_cause_summary: str = Field(description="Confirmed or primary suspected root cause")
    resolution_summary: str = Field(description="Verified remediation actions taken")
    verification_status: str = Field(description="Post-action recovery verification status")
    timeline: List[TimelineEventSchema] = Field(
        default_factory=list, description="Chronological audit timeline from genesis to resolution"
    )
    contributing_factors: List[str] = Field(
        default_factory=list, description="Environmental, dependency, or architectural contributing factors"
    )
    failed_or_rolled_back_actions: List[str] = Field(
        default_factory=list, description="Actions that failed, were denied, or were rolled back"
    )
    action_items: List[str] = Field(
        default_factory=list, description="Follow-up engineering tasks to prevent recurrence"
    )
    hindsight_lessons: str = Field(
        description="Institutional knowledge and patterns synthesized from Hindsight memory"
    )
    markdown_content: str = Field(
        description="Complete GitHub-flavored Markdown post-mortem document"
    )

