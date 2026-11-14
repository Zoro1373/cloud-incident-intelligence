"""Alertmanager and Monitoring Webhook Ingestion with Intelligent Deduplication."""

import logging
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.agents.orchestrator import IncidentOrchestrator
from backend.app.api.v1.endpoints.incidents import _generate_next_incident_id, get_app_memory_service
from backend.app.db.models.incident import IncidentModel
from backend.app.db.session import get_db_session
from backend.app.schemas.incident import (
    IncidentSeverity,
    IncidentSource,
    IncidentState,
    RootCauseStatus,
    VerificationStatus,
)
from backend.app.services.audit.hash_chain import AuditHashChainService

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post(
    "/alertmanager",
    status_code=status.HTTP_200_OK,
    summary="Ingest Prometheus Alertmanager alerts with active incident deduplication",
)
async def alertmanager_webhook(
    payload: Dict[str, Any],
    db: AsyncSession = Depends(get_db_session),
) -> Dict[str, Any]:
    """Ingest Prometheus Alertmanager webhook alert.
    
    If an open incident already exists for the affected service, deduplicates and merges.
    Otherwise, provisions a new incident and initiates LangGraph multi-agent orchestration.
    """
    alerts: List[Dict[str, Any]] = payload.get("alerts", [])
    primary_alert = alerts[0] if alerts else {}

    labels = primary_alert.get("labels", {})
    annotations = primary_alert.get("annotations", {})

    service = labels.get("service") or labels.get("app") or "unknown-service"
    alertname = labels.get("alertname", "InfrastructureAlert")
    title = annotations.get("summary") or f"{alertname} on {service}"
    description = annotations.get("description") or f"Alertmanager alert {alertname} firing on {service}"
    severity_str = labels.get("severity", "warning").upper()

    severity = (
        IncidentSeverity.SEV1 if severity_str in ["CRITICAL", "PAGE"]
        else IncidentSeverity.SEV2 if severity_str in ["WARNING", "ERROR"]
        else IncidentSeverity.SEV3
    )

    # Check for existing open incident for this service (deduplication check)
    open_states = ["RECEIVED", "CLASSIFIED", "INVESTIGATING", "ASSESSED", "PROPOSED", "AWAITING_APPROVAL", "EXECUTING", "VERIFYING"]
    stmt = (
        select(IncidentModel)
        .where(
            IncidentModel.service == service,
            IncidentModel.state.in_(open_states),
        )
        .order_by(IncidentModel.created_at.desc())
    )
    res = await db.execute(stmt)
    existing_open = res.scalars().first()

    if existing_open:
        # Deduplicate against active incident
        await AuditHashChainService.append_record(
            session=db,
            actor="webhook:alertmanager",
            event_type="ALERT_DEDUPLICATED",
            incident_id=existing_open.id,
            payload={
                "alertname": alertname,
                "service": service,
                "fingerprint": primary_alert.get("fingerprint"),
                "startsAt": primary_alert.get("startsAt"),
            },
        )
        await db.commit()

        state_val = existing_open.state.value if hasattr(existing_open.state, "value") else str(existing_open.state)
        return {
            "deduplicated": True,
            "incident_id": existing_open.id,
            "state": state_val,
            "message": f"Alert deduplicated against active open incident {existing_open.id}",
        }

    # No open incident exists: create new incident
    incident_id = await _generate_next_incident_id(db)

    incident = IncidentModel(
        id=incident_id,
        source=IncidentSource.ALERT,
        title=title,
        description=description,
        cloud_provider="k8s-sim",
        service=service,
        environment=labels.get("environment", "prod"),
        categories=[],
        severity=severity,
        state=IncidentState.RECEIVED,
        root_cause_status=RootCauseStatus.UNKNOWN,
        verification_status=VerificationStatus.NOT_RUN,
    )
    db.add(incident)
    await db.flush()

    # Log INCIDENT_CREATED audit event
    await AuditHashChainService.append_record(
        session=db,
        actor="webhook:alertmanager",
        event_type="INCIDENT_CREATED",
        incident_id=incident_id,
        payload={
            "alertname": alertname,
            "service": service,
            "title": title,
            "raw_alert": primary_alert,
        },
    )

    # Run Orchestrator
    mem_service = await get_app_memory_service()
    orchestrator = IncidentOrchestrator(memory_service=mem_service)

    final_state = await orchestrator.investigate_incident(
        incident_id=incident_id,
        title=title,
        description=description,
        service=service,
        cloud_provider="k8s-sim",
        environment=labels.get("environment", "prod"),
        severity=severity.value,
        symptoms=[title, description],
        categories=[],
        db_session=db,
    )

    # Log INCIDENT_ASSESSED audit event
    await AuditHashChainService.append_record(
        session=db,
        actor="ORCH",
        event_type="INCIDENT_ASSESSED",
        incident_id=incident_id,
        payload={
            "state": final_state.get("state"),
            "categories": final_state.get("categories"),
            "knowledge_class": final_state.get("knowledge_classification", {}).get("knowledge_class"),
        },
    )

    await db.commit()
    await db.refresh(incident)

    state_val = incident.state.value if hasattr(incident.state, "value") else str(incident.state)
    return {
        "deduplicated": False,
        "incident_id": incident.id,
        "state": state_val,
        "message": f"New incident {incident.id} created and orchestrated from alert",
    }

