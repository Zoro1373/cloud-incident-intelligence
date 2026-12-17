"""Pydantic v2 wire schemas for SRE Analytics & Telemetry Summary (T-028)."""

from typing import Any, Dict, List
from pydantic import BaseModel, Field


class AnalyticsSummaryResponse(BaseModel):
    """Platform-wide SRE metrics, agent telemetry, and recovery analytics."""

    total_incidents: int = Field(default=0, description="Total incidents ingested")
    open_incidents: int = Field(default=0, description="Active incidents not yet resolved/closed/halted")
    resolved_or_closed_incidents: int = Field(default=0, description="Incidents in RESOLVED or CLOSED state")
    halted_or_escalated_incidents: int = Field(default=0, description="Incidents in HALTED or ESCALATED state")
    estimated_mttr_seconds: float = Field(default=0.0, description="Mean Time To Resolution in seconds")
    by_severity: Dict[str, int] = Field(default_factory=dict, description="Incident count grouped by SEV1..SEV4")
    by_state: Dict[str, int] = Field(default_factory=dict, description="Incident count grouped by lifecycle state")
    by_knowledge_class: Dict[str, int] = Field(
        default_factory=dict, description="Incident count grouped by KNOWN, RELATED, UNKNOWN"
    )
    total_actions_proposed: int = Field(default=0, description="Total remediation actions proposed")
    actions_succeeded: int = Field(default=0, description="Actions verified and succeeded")
    actions_rolled_back: int = Field(default=0, description="Actions automatically rolled back due to regression")
    actions_awaiting_approval: int = Field(default=0, description="Actions currently gated awaiting human approval")
    total_recovery_points_captured: int = Field(default=0, description="Pre-action recovery snapshots captured")
    verified_memories_retained: int = Field(
        default=0, description="Human-confirmed resolutions retained in iir-verified bank"
    )
    specialist_activity: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Per-agent telemetry: agent_id, reports_count, avg_confidence",
    )
    audit_chain_valid: bool = Field(default=True, description="SHA-256 cryptographic audit chain integrity status")
    audit_records_count: int = Field(default=0, description="Total records in append-only audit log")
