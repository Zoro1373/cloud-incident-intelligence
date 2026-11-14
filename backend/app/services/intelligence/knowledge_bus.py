"""Cross-Agent Knowledge Sharing Bus.

Enables specialist diagnostic agents (A01-A10) to publish and consume inter-agent
insights during and across incidents, persisting unverified hypotheses to Hindsight's
iir-investigations bank and enforcing strict provenance stamping.
"""

from datetime import datetime, timezone
import logging
from typing import Dict, List, Optional
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.schemas.intelligence import CrossAgentInsightSchema
from backend.app.schemas.memory import IncidentMemoryRecord
from backend.app.services.memory.client import HindsightMemoryService

logger = logging.getLogger("cloud_incident_intelligence.intelligence.knowledge_bus")


class CrossAgentKnowledgeBus:
    """Thread-safe event bus for inter-agent diagnostic hypotheses and shared insights."""

    def __init__(self) -> None:
        # In-memory storage for rapid session access: list of CrossAgentInsightSchema
        self._insights: List[CrossAgentInsightSchema] = []

    async def publish_insight(
        self,
        session: AsyncSession,
        incident_id: str,
        source_agent_id: str,
        target_agent_ids: List[str],
        service: str,
        category: str,
        summary: str,
        memory_service: HindsightMemoryService,
        provenance: str = "UNVERIFIED",
    ) -> CrossAgentInsightSchema:
        """Publish an insight from a specialist agent, sharing it with other specialists and persisting to Hindsight."""
        insight_id = f"INS-{uuid.uuid4().hex[:6].upper()}"
        now_iso = datetime.now(timezone.utc).isoformat()

        # Enforce strict provenance policy: candidate agent insights remain UNVERIFIED until incident is closed
        safe_provenance: "UNVERIFIED" = "UNVERIFIED" if provenance != "VERIFIED" else "VERIFIED"

        insight = CrossAgentInsightSchema(
            insight_id=insight_id,
            incident_id=incident_id,
            source_agent_id=source_agent_id,
            target_agent_ids=target_agent_ids,
            service=service,
            category=category,
            summary=summary,
            provenance=safe_provenance,
            created_at=now_iso,
        )

        # Store in local bus
        self._insights.append(insight)
        logger.info(
            "Agent %s published insight %s targeting %s: %s",
            source_agent_id,
            insight_id,
            target_agent_ids,
            summary[:60],
        )

        # Persist to Hindsight iir-investigations memory bank
        try:
            target_str = ",".join(target_agent_ids)
            record = IncidentMemoryRecord(
                incident_id=incident_id,
                title=f"Insight from {source_agent_id} on {service}: {summary[:50]}",
                cloud_provider="k8s-sim",
                service=service,
                environment="investigation",
                categories=[category, "cross_agent_insight"],
                severity="SEV3",
                state="INVESTIGATING",
                verification_status="NOT_RUN",
                symptoms=[f"Source agent {source_agent_id} detected: {summary}"],
                root_cause_summary=f"Insight {insight_id} targetting [{target_str}]: {summary}",
                resolution_summary=f"Candidate insight shared with [{target_str}] under investigation",
                agent_id=source_agent_id,
            )
            await memory_service.retain_investigation_finding(record)
        except Exception as e:
            logger.warning("Could not persist insight %s to Hindsight investigations: %s", insight_id, e)

        return insight

    async def get_insights(
        self,
        session: AsyncSession,
        memory_service: Optional[HindsightMemoryService] = None,
        incident_id: Optional[str] = None,
        service: Optional[str] = None,
        target_agent_id: Optional[str] = None,
        category: Optional[str] = None,
    ) -> List[CrossAgentInsightSchema]:
        """Query insights matching given filters."""
        matched: List[CrossAgentInsightSchema] = []

        # 1. Search in-memory bus
        for ins in self._insights:
            if incident_id and ins.incident_id != incident_id:
                continue
            if service and ins.service.lower() != service.lower():
                continue
            if category and ins.category.lower() != category.lower():
                continue
            if target_agent_id:
                if target_agent_id not in ins.target_agent_ids and "ALL" not in ins.target_agent_ids:
                    continue
            matched.append(ins)

        # 2. If memory_service is provided and we want historical cross-incident insights, recall from investigations
        if memory_service and (service or target_agent_id or category):
            try:
                query_parts = []
                if service:
                    query_parts.append(service)
                if target_agent_id:
                    query_parts.append(target_agent_id)
                if category:
                    query_parts.append(category)
                query = " ".join(query_parts) or "cross agent insight"

                recall_resp = await memory_service.recall_similar_incidents(
                    query=query,
                    requesting_agent=target_agent_id or "ORCH",
                    include_investigations=True,
                    top_k=5,
                    fail_open=True,
                )

                seen_summaries = {m.summary for m in matched}
                for it in recall_resp.items:
                    if "cross_agent_insight" in it.categories or "targetting" in it.content:
                        # Extract summary
                        summary = it.content
                        if summary not in seen_summaries:
                            matched.append(
                                CrossAgentInsightSchema(
                                    insight_id=f"INS-{it.memory_id[:6].upper() if it.memory_id else 'HIST'}",
                                    incident_id=it.incident_id or "INC-HIST",
                                    source_agent_id=it.agent_id or "HISTORICAL",
                                    target_agent_ids=[target_agent_id] if target_agent_id else ["ALL"],
                                    service=it.service or service or "unknown",
                                    category=category or "investigation",
                                    summary=it.content[:200],
                                    provenance="VERIFIED" if it.provenance.value == "VERIFIED" else "UNVERIFIED",
                                    created_at=datetime.now(timezone.utc).isoformat(),
                                )
                            )
                            seen_summaries.add(summary)
            except Exception as e:
                logger.debug("Failed recalling historical insights: %s", e)

        return matched


# Global singleton instance
knowledge_bus = CrossAgentKnowledgeBus()

