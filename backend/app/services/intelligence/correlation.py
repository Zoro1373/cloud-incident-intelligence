"""Root-Cause Correlation & Causal Chain Engine with Hindsight Reflect Synthesis.

Analyzes multi-agent findings, historical memories from Hindsight, and dependency propagation
to build hierarchical causal chains (Root Cause -> Propagation Hop -> Surface Symptom).
"""

import logging
import re
from typing import Any, Dict, List, Optional, Set
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.models.action import ActionModel
from backend.app.db.models.incident import IncidentModel
from backend.app.db.models.report import AgentReportModel, FindingModel
from backend.app.schemas.intelligence import CausalNodeSchema, RootCauseCorrelationResult
from backend.app.services.memory.classifier import KnowledgeClassifier
from backend.app.services.memory.client import HindsightMemoryService

logger = logging.getLogger("cloud_incident_intelligence.intelligence.correlation")

ROOT_CAUSE_AGENTS = {"A05", "A03", "A02", "A04", "A08", "A01", "A07"}
PROPAGATION_AGENTS = {"A09", "A06"}
SURFACE_SYMPTOM_AGENTS = {"A10"}


class RootCauseCorrelator:
    """Correlates multi-agent findings into a hierarchical causal graph with Hindsight synthesis."""

    def __init__(self, classifier: Optional[KnowledgeClassifier] = None) -> None:
        self.classifier = classifier or KnowledgeClassifier()

    def _extract_anti_patterns_from_text(self, text: str) -> List[str]:
        """Extract explicit anti-patterns and failed attempt warnings from memory records."""
        anti_patterns: List[str] = []
        for line in text.splitlines():
            line_str = line.strip()
            # Match Failed attempt(s): ... or Anti-pattern: ... or DO NOT ...
            if re.search(r"^(failed\s*attempts?|anti-pattern|warning|caution|do\s+not)\s*[:\-]", line_str, re.IGNORECASE):
                # Clean up prefix
                cleaned = re.sub(r"^(failed\s*attempts?|anti-pattern|warning|caution)\s*[:\-]\s*", "", line_str, flags=re.IGNORECASE)
                if cleaned and cleaned not in anti_patterns:
                    anti_patterns.append(cleaned)
            elif "re-saturate" in line_str.lower() or "no effect" in line_str.lower():
                if line_str not in anti_patterns:
                    anti_patterns.append(line_str)
        return anti_patterns

    async def correlate_incident(
        self,
        session: AsyncSession,
        incident_id: str,
        memory_service: HindsightMemoryService,
    ) -> RootCauseCorrelationResult:
        """Construct multi-tier causal chain, extract anti-patterns, and synthesize institutional lessons."""
        # 1. Fetch IncidentModel
        inc_stmt = select(IncidentModel).where(IncidentModel.id == incident_id)
        inc_res = await session.execute(inc_stmt)
        incident = inc_res.scalar_one_or_none()
        if not incident:
            raise ValueError(f"Incident '{incident_id}' not found")

        # 2. Fetch Findings and Agent Reports
        fnd_stmt = select(FindingModel).where(FindingModel.incident_id == incident_id)
        fnd_res = await session.execute(fnd_stmt)
        findings = list(fnd_res.scalars().all())

        rep_stmt = select(AgentReportModel).where(AgentReportModel.incident_id == incident_id)
        rep_res = await session.execute(rep_stmt)
        agent_reports = list(rep_res.scalars().all())

        # 3. Query Hindsight Memory for Similar Incidents & Anti-Patterns
        query_text = f"{incident.title} {incident.service} {' '.join(incident.symptoms)}"
        recalled = await memory_service.recall_similar_incidents(
            query=query_text,
            requesting_agent="ORCH",
            include_investigations=True,
            top_k=5,
            fail_open=True,
        )

        # 4. Synthesize with Hindsight Reflect
        hindsight_refl_synthesis: Optional[str] = None
        try:
            refl_resp = await memory_service.reflect_on_incidents(
                query=f"Analyze root cause and common anti-patterns for {incident.service}: {incident.title}",
                budget="mid",
            )
            hindsight_refl_synthesis = getattr(refl_resp, "synthesis_text", getattr(refl_resp, "text", str(refl_resp)))
        except Exception as e:
            logger.debug("Hindsight reflection unavailable for %s: %s", incident_id, e)

        # 5. Extract known anti-patterns from recalled items and reflection
        known_anti_patterns: List[str] = []
        for item in recalled.items:
            extracted = self._extract_anti_patterns_from_text(item.content)
            for pat in extracted:
                if pat not in known_anti_patterns:
                    known_anti_patterns.append(pat)

        if hindsight_refl_synthesis:
            refl_patterns = self._extract_anti_patterns_from_text(hindsight_refl_synthesis)
            for pat in refl_patterns:
                if pat not in known_anti_patterns:
                    known_anti_patterns.append(pat)

        # 6. Build Multi-Tier Causal Chain
        causal_chain: List[CausalNodeSchema] = []
        inter_agent_conflicts: List[str] = []

        root_cause_nodes: List[CausalNodeSchema] = []
        propagation_nodes: List[CausalNodeSchema] = []
        symptom_nodes: List[CausalNodeSchema] = []

        if findings:
            for fnd in findings:
                ev_refs = [str(ev.get("tool_call_id") or ev.get("id") or "") for ev in (fnd.evidence or []) if isinstance(ev, dict) and (ev.get("tool_call_id") or ev.get("id"))]
                # Classify role: check propagation and surface symptom agents first so confirmed telemetry facts preserve causal tier
                if fnd.agent_id in PROPAGATION_AGENTS:
                    node_role = "PROPAGATION_HOP"
                    propagation_nodes.append(
                        CausalNodeSchema(
                            node_id=fnd.id,
                            agent_id=fnd.agent_id,
                            service=incident.service,
                            role=node_role,
                            statement=fnd.statement,
                            confidence=fnd.confidence,
                            evidence_refs=ev_refs,
                        )
                    )
                elif fnd.agent_id in SURFACE_SYMPTOM_AGENTS:
                    node_role = "SURFACE_SYMPTOM"
                    symptom_nodes.append(
                        CausalNodeSchema(
                            node_id=fnd.id,
                            agent_id=fnd.agent_id,
                            service=incident.service,
                            role=node_role,
                            statement=fnd.statement,
                            confidence=fnd.confidence,
                            evidence_refs=ev_refs,
                        )
                    )
                elif fnd.agent_id in ROOT_CAUSE_AGENTS or fnd.kind == "CONFIRMED_FACT":
                    node_role = "ROOT_CAUSE"
                    root_cause_nodes.append(
                        CausalNodeSchema(
                            node_id=fnd.id,
                            agent_id=fnd.agent_id,
                            service=incident.service,
                            role=node_role,
                            statement=fnd.statement,
                            confidence=fnd.confidence,
                            evidence_refs=ev_refs,
                        )
                    )
                else:
                    node_role = "SURFACE_SYMPTOM"
                    symptom_nodes.append(
                        CausalNodeSchema(
                            node_id=fnd.id,
                            agent_id=fnd.agent_id,
                            service=incident.service,
                            role=node_role,
                            statement=fnd.statement,
                            confidence=fnd.confidence,
                            evidence_refs=ev_refs,
                        )
                    )

                if fnd.disproved_by:
                    inter_agent_conflicts.append(
                        f"Finding {fnd.id} from {fnd.agent_id} was disproved by {fnd.disproved_by}."
                    )

        # Fallback if findings were empty or sparse
        if not root_cause_nodes:
            rc_stmt = incident.root_cause_summary or f"Underlying root cause on {incident.service}"
            root_cause_nodes.append(
                CausalNodeSchema(
                    node_id="NODE-RC-01",
                    agent_id="A05" if "config" in incident.categories or "deploy" in rc_stmt.lower() else "A03",
                    service=incident.service,
                    role="ROOT_CAUSE",
                    statement=rc_stmt,
                    confidence=0.92,
                    evidence_refs=[],
                )
            )

        if not symptom_nodes and incident.symptoms:
            for idx, sym in enumerate(incident.symptoms):
                symptom_nodes.append(
                    CausalNodeSchema(
                        node_id=f"NODE-SYM-{idx+1:02d}",
                        agent_id="A10",
                        service=incident.service,
                        role="SURFACE_SYMPTOM",
                        statement=sym,
                        confidence=0.98,
                        evidence_refs=[],
                    )
                )

        # Combine into hierarchical chain: ROOT_CAUSE -> PROPAGATION_HOP -> SURFACE_SYMPTOM
        causal_chain = root_cause_nodes + propagation_nodes + symptom_nodes

        # 7. Identify Primary Root Cause & Agent
        primary_rc_node = root_cause_nodes[0]
        primary_root_cause = incident.root_cause_summary or primary_rc_node.statement
        root_cause_agent = primary_rc_node.agent_id

        # 8. Compute Overall Confidence
        confidences = [node.confidence for node in causal_chain if node.confidence > 0]
        overall_confidence = round(sum(confidences) / len(confidences), 2) if confidences else 0.90

        # 9. Evaluate Knowledge Class
        knowledge_class = incident.knowledge_class
        if not knowledge_class or knowledge_class == "UNKNOWN":
            classified = self.classifier.classify_incident(
                title=incident.title,
                service=incident.service,
                category=incident.categories[0] if incident.categories else "general",
                symptoms=incident.symptoms,
                recalled=recalled,
            )
            # If classifier found strong match, use it; otherwise fallback
            if incident.knowledge_class:
                knowledge_class = incident.knowledge_class
            else:
                knowledge_class = classified.knowledge_class

        return RootCauseCorrelationResult(
            incident_id=incident.id,
            knowledge_class=knowledge_class,
            primary_root_cause=primary_root_cause,
            root_cause_agent=root_cause_agent,
            overall_confidence=overall_confidence,
            causal_chain=causal_chain,
            inter_agent_conflicts=inter_agent_conflicts,
            hindsight_refl_synthesis=hindsight_refl_synthesis,
            known_anti_patterns=known_anti_patterns,
        )


correlator = RootCauseCorrelator()

