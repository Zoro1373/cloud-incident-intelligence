"""Incident Replay Engine (Feature F15).

Reconstructs chronological incident execution from the cryptographic audit log and
re-evaluates Knowledge Classification against current Hindsight memory to demonstrate
institutional learning over time.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.models.audit import AuditRecordModel
from backend.app.db.models.incident import IncidentModel
from backend.app.schemas.advanced import IncidentReplayResponse, ReplayStepSchema
from backend.app.services.memory.classifier import KnowledgeClassifier
from backend.app.services.memory.client import HindsightMemoryService


class IncidentReplayEngine:
    """Replays audit timelines and compares historical vs. current Hindsight classification."""

    def __init__(self) -> None:
        self.classifier = KnowledgeClassifier()

    async def replay_incident(
        self,
        session: AsyncSession,
        incident_id: str,
        memory_service: HindsightMemoryService,
    ) -> IncidentReplayResponse:
        """Replay an incident's audit timeline and re-classify against current Hindsight memory."""
        inc_res = await session.execute(select(IncidentModel).where(IncidentModel.id == incident_id))
        incident = inc_res.scalar_one_or_none()
        if not incident:
            raise ValueError(f"Incident '{incident_id}' not found")

        audit_res = await session.execute(
            select(AuditRecordModel)
            .where(AuditRecordModel.incident_id == incident_id)
            .order_by(AuditRecordModel.seq.asc())
        )
        audit_records = list(audit_res.scalars().all())

        steps = [
            ReplayStepSchema(
                step_index=idx + 1,
                timestamp=rec.ts.isoformat() if rec.ts else "",
                actor=rec.actor,
                event_type=rec.event_type,
                summary=f"{rec.event_type} by {rec.actor}",
            )
            for idx, rec in enumerate(audit_records)
        ]

        # Re-evaluate against current Hindsight memory state
        query = f"{incident.title} {incident.service} {' '.join(incident.symptoms)}".strip()
        recalled = await memory_service.recall_similar_incidents(
            query=query,
            requesting_agent="ORCH",
            include_investigations=True,
            top_k=5,
            fail_open=True,
        )

        primary_category = incident.categories[0] if incident.categories else "general"
        reclassified = self.classifier.classify_incident(
            title=incident.title,
            service=incident.service,
            category=primary_category,
            symptoms=incident.symptoms,
            recalled=recalled,
        )

        orig_kc = (
            incident.knowledge_class.value
            if hasattr(incident.knowledge_class, "value")
            else incident.knowledge_class
        )
        new_kc = reclassified.knowledge_class

        if orig_kc != new_kc:
            evolution_note = (
                f"Institutional memory evolved: originally classified as '{orig_kc or 'UNCLASSIFIED'}', "
                f"now classified as '{new_kc}' ({reclassified.reasoning})."
            )
        else:
            evolution_note = (
                f"Classification remained '{new_kc}' across {recalled.verified_count} verified and "
                f"{reclassified.matched_incident_ids} matched memory records."
            )

        orig_state = incident.state.value if hasattr(incident.state, "value") else str(incident.state)

        return IncidentReplayResponse(
            incident_id=incident.id,
            original_state=orig_state,
            original_knowledge_class=orig_kc,
            replayed_knowledge_class=new_kc,
            total_audit_steps=len(steps),
            steps=steps,
            memory_evolution_note=evolution_note,
        )


replay_engine = IncidentReplayEngine()
