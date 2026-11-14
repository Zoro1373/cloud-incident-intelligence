"""Incident Memory Schemas for Hindsight Integration.

Defines Pydantic v2 data models for:
- Incident memory records with canonical formatting and SHA-256 deduplication
- Recalled memory items with explicit bank provenance (VERIFIED vs. UNVERIFIED)
- Reflect synthesis responses
- Multi-signal knowledge classification results
"""

import hashlib
import re
from enum import Enum
from typing import List, Literal, Optional
from pydantic import BaseModel, Field


class MemoryBankType(str, Enum):
    """Memory bank identifiers."""

    VERIFIED = "iir-verified"
    INVESTIGATIONS = "iir-investigations"


class MemoryProvenance(str, Enum):
    """Origin bank provenance for recalled memories."""

    VERIFIED = "VERIFIED"
    UNVERIFIED = "UNVERIFIED"


class HumanConfirmation(BaseModel):
    """Human engineer confirmation required to promote an incident to the verified bank."""

    user: str
    timestamp: str
    notes: str


class IncidentMemoryRecord(BaseModel):
    """Structured representation of an incident for persistent retention in Hindsight."""

    incident_id: str = Field(..., description="Unique incident identifier, e.g. INC-2026-0001")
    title: str = Field(..., description="Short descriptive title of the incident")
    cloud_provider: str = Field(..., description="Provider: k8s-sim, aws, gcp, azure")
    service: str = Field(..., description="Affected service, e.g. checkout-api")
    environment: str = Field(..., description="Target environment: dev, staging, prod")
    categories: List[str] = Field(default_factory=list, description="Problem domains: database, config, etc.")
    severity: str = Field(..., description="Severity level: SEV1, SEV2, SEV3, SEV4")
    state: str = Field(..., description="Lifecycle state: CLOSED, INVESTIGATING, etc.")
    verification_status: str = Field(..., description="Verification status: PASSED, NOT_RUN, FAILED")
    symptoms: List[str] = Field(default_factory=list, description="Observed symptoms and error strings")
    root_cause_summary: str = Field(..., description="Confirmed or suspected root cause")
    resolution_summary: str = Field(..., description="Confirmed or proposed remediation")
    failed_attempts: List[str] = Field(default_factory=list, description="Actions attempted that failed and why")
    agent_id: str = Field(default="ORCH", description="Authoring or querying agent identifier")
    human_confirmation: Optional[HumanConfirmation] = Field(
        default=None, description="Human approval details gating verified retention"
    )

    def to_canonical_content(self) -> str:
        """Format into the canonical bracketed header + structured natural language template."""
        categories_str = ",".join(self.categories) if self.categories else "general"
        header = (
            f"[{self.incident_id}]"
            f"[provider={self.cloud_provider}]"
            f"[service={self.service}]"
            f"[category={categories_str}]"
            f"[agent={self.agent_id}]"
        )

        confirm_text = ""
        if self.human_confirmation:
            confirm_text = (
                f" (Confirmed by {self.human_confirmation.user} on {self.human_confirmation.timestamp})"
            )

        symptoms_text = "; ".join(self.symptoms) if self.symptoms else "None recorded"
        failed_text = ""
        if self.failed_attempts:
            failed_text = f"\nFailed attempts: {'; '.join(self.failed_attempts)}"

        return (
            f"{header}\n"
            f"Title: {self.title}\n"
            f"Severity: {self.severity} | Environment: {self.environment}\n"
            f"Status: {self.state} (Verification: {self.verification_status}){confirm_text}\n"
            f"Symptoms: {symptoms_text}\n"
            f"Root cause: {self.root_cause_summary}\n"
            f"Resolution: {self.resolution_summary}"
            f"{failed_text}"
        )

    def compute_sha256(self) -> str:
        """Compute SHA-256 hash of canonical content for idempotent deduplication."""
        canonical = self.to_canonical_content().strip()
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class RecalledMemoryItem(BaseModel):
    """An atomic memory item returned by recall with bank provenance attached."""

    memory_id: str
    content: str
    bank_id: str
    provenance: MemoryProvenance
    score: float = 0.0
    incident_id: Optional[str] = None
    service: Optional[str] = None
    categories: List[str] = Field(default_factory=list)
    agent_id: Optional[str] = None


class RecallResponse(BaseModel):
    """Consolidated recall results across queried memory banks."""

    query: str
    requesting_agent: str
    items: List[RecalledMemoryItem] = Field(default_factory=list)
    verified_count: int = 0
    unverified_count: int = 0


class ReflectResponse(BaseModel):
    """Synthesized reflection over incident memories."""

    query: str
    bank_id: str
    synthesis_text: str
    sources: List[str] = Field(default_factory=list)
    is_advisory_hypothesis: bool = True


class KnowledgeClassificationResult(BaseModel):
    """Multi-signal classification deciding Known, Related, or Unknown path."""

    knowledge_class: Literal["KNOWN", "RELATED", "UNKNOWN"]
    confidence: float
    matched_incident_ids: List[str] = Field(default_factory=list)
    symptom_overlap_score: float = 0.0
    service_match: bool = False
    has_verified_resolution: bool = False
    reasoning: str


def parse_canonical_header(content: str) -> dict:
    """Parse bracketed header [INC-XXXX-XXXX][provider=...][service=...][category=...][agent=...]."""
    meta: dict = {
        "incident_id": None,
        "provider": None,
        "service": None,
        "categories": [],
        "agent": None,
    }
    match = re.search(r"\[(INC-[^\]]+)\]", content)
    if match:
        meta["incident_id"] = match.group(1)

    provider_match = re.search(r"\[provider=([^\]]+)\]", content)
    if provider_match:
        meta["provider"] = provider_match.group(1)

    service_match = re.search(r"\[service=([^\]]+)\]", content)
    if service_match:
        meta["service"] = service_match.group(1)

    cat_match = re.search(r"\[category=([^\]]+)\]", content)
    if cat_match:
        meta["categories"] = [c.strip() for c in cat_match.group(1).split(",") if c.strip()]

    agent_match = re.search(r"\[agent=([^\]]+)\]", content)
    if agent_match:
        meta["agent"] = agent_match.group(1)

    return meta

