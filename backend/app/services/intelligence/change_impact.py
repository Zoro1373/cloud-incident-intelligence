"""Change Impact & Blast-Radius Analyzer.

Evaluates upstream/downstream service dependency topology, calculates blast radius scores,
assesses customer-facing SLA breach risks, and defines mandatory pre-action safeguards.
"""

import logging
import re
from typing import Dict, List, Set
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.models.action import ActionModel
from backend.app.db.models.incident import IncidentModel
from backend.app.db.models.report import FindingModel
from backend.app.schemas.intelligence import ChangeImpactReport

logger = logging.getLogger("cloud_incident_intelligence.intelligence.change_impact")

# Canonical Service Dependency Topology Graph (Upstream -> Downstream dependents)
DEPENDENCY_GRAPH: Dict[str, List[str]] = {
    "postgres-db": ["checkout-api", "order-service", "payment-service", "api-gateway"],
    "database": ["checkout-api", "order-service", "payment-service", "api-gateway"],
    "redis-cache": ["cart-service", "session-service", "api-gateway"],
    "checkout-api": ["cart-service", "frontend-web", "api-gateway"],
    "cart-service": ["frontend-web", "api-gateway"],
    "order-service": ["payment-service", "api-gateway"],
    "payment-service": ["api-gateway"],
    "auth-service": ["checkout-api", "cart-service", "order-service", "api-gateway"],
    "api-gateway": ["public-ingress", "mobile-app", "web-clients"],
}


class ChangeImpactAnalyzer:
    """Computes downstream blast radius, SLA breach risks, and recommended safeguards."""

    @staticmethod
    def _extract_changes_from_findings(findings: List[FindingModel], incident: IncidentModel) -> List[str]:
        """Inspect findings and incident description for deployment revisions and config changes."""
        changes: List[str] = []
        text_corpus = f"{incident.title} {incident.description} {incident.root_cause_summary or ''}"

        for fnd in findings:
            text_corpus += f" {fnd.statement}"

        # Match deployment revisions e.g. 7f3a, rev-12, deploy v1.2.3
        rev_matches = re.findall(r"(?:deploy|deployment|revision|commit|build)\s+([a-zA-Z0-9_\-\.]+)", text_corpus, re.IGNORECASE)
        for rev in rev_matches:
            msg = f"Deployment revision {rev} on {incident.service}"
            if msg not in changes:
                changes.append(msg)

        # Match config alterations e.g. DB_POOL_MAX lowered to 20
        cfg_matches = re.findall(r"([A-Z0-9_]{3,}\s+(?:lowered|increased|changed|modified|set)\s+to\s+[0-9a-zA-Z_\-]+)", text_corpus, re.IGNORECASE)
        for cfg in cfg_matches:
            msg = f"Configuration modification: {cfg}"
            if msg not in changes:
                changes.append(msg)

        if not changes:
            changes.append(f"Recent deployment or configuration alteration on {incident.service}")

        return changes

    async def analyze_impact(
        self,
        session: AsyncSession,
        incident_id: str,
    ) -> ChangeImpactReport:
        """Analyze dependency blast radius and calculate risk profile for an incident."""
        # 1. Fetch IncidentModel
        inc_stmt = select(IncidentModel).where(IncidentModel.id == incident_id)
        inc_res = await session.execute(inc_stmt)
        incident = inc_res.scalar_one_or_none()
        if not incident:
            raise ValueError(f"Incident '{incident_id}' not found")

        # 2. Fetch Findings and Actions
        fnd_stmt = select(FindingModel).where(FindingModel.incident_id == incident_id)
        fnd_res = await session.execute(fnd_stmt)
        findings = list(fnd_res.scalars().all())

        act_stmt = select(ActionModel).where(ActionModel.incident_id == incident_id)
        act_res = await session.execute(act_stmt)
        actions = list(act_res.scalars().all())

        # 3. Detect changes
        detected_changes = self._extract_changes_from_findings(findings, incident)

        # 4. Compute directly affected services
        directly_affected: Set[str] = {incident.service}
        for act in actions:
            for res in act.target_resources:
                if "/" in res:
                    svc = res.split("/")[1]
                    directly_affected.add(svc)

        # 5. Compute downstream blast radius using dependency graph
        downstream: Set[str] = set()
        queue = list(directly_affected)
        visited = set()

        while queue:
            curr = queue.pop(0)
            if curr in visited:
                continue
            visited.add(curr)

            # Check exact match or normalized service name
            matched_deps = DEPENDENCY_GRAPH.get(curr, [])
            if not matched_deps:
                # Try fuzzy key match e.g. "postgres" in "postgres-db"
                for k, v in DEPENDENCY_GRAPH.items():
                    if k in curr or curr in k:
                        matched_deps = v
                        break

            for dep in matched_deps:
                if dep not in directly_affected:
                    downstream.add(dep)
                    queue.append(dep)

        directly_affected_list = sorted(list(directly_affected))
        downstream_list = sorted(list(downstream))

        # 6. Calculate Blast Radius Score (0.0 to 1.0)
        base_score = 0.25
        service_factor = len(downstream_list) * 0.18
        sev_factor = 0.20 if incident.severity == "SEV1" else (0.15 if incident.severity == "SEV2" else 0.05)
        raw_score = min(1.0, base_score + service_factor + sev_factor)
        blast_radius_score = round(raw_score, 2)

        # 7. Evaluate SLA Breach Risk
        if blast_radius_score >= 0.75 or incident.severity == "SEV1":
            sla_breach_risk = "CRITICAL"
        elif blast_radius_score >= 0.55 or incident.severity == "SEV2":
            sla_breach_risk = "HIGH"
        elif blast_radius_score >= 0.35 or incident.severity == "SEV3":
            sla_breach_risk = "MEDIUM"
        else:
            sla_breach_risk = "LOW"

        # 8. Define Recommended Safeguards
        recommended_safeguards: List[str] = [
            "Capture pre-action STATE_EXPORT or snapshot recovery point (SNP-...) prior to executing changes.",
            "Require Level 2 Engineer or Level 3 Security Approver cryptographic authorization and approval.",
            "Enable upstream rate-limiting / circuit breaker on dependent services to prevent retry amplification.",
            "Verify post-remediation latency SLO (< 500ms) and zero HTTP 5xx errors for a 5-minute stability window.",
        ]

        # Additional specific safeguards for high/critical risks
        if sla_breach_risk in ("HIGH", "CRITICAL"):
            recommended_safeguards.append(
                "Notify SRE incident commander and prepare standby failover replicas before applying configuration updates."
            )
            recommended_safeguards.append(
                "Require explicit typed confirmation of target resource identifier before execution."
            )

        return ChangeImpactReport(
            incident_id=incident.id,
            service=incident.service,
            detected_changes=detected_changes,
            directly_affected_services=directly_affected_list,
            downstream_blast_radius=downstream_list,
            blast_radius_score=blast_radius_score,
            sla_breach_risk=sla_breach_risk,
            recommended_safeguards=recommended_safeguards,
        )


impact_analyzer = ChangeImpactAnalyzer()

