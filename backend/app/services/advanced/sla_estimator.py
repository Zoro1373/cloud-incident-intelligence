"""Downtime Estimation & SLA Error-Budget Risk Monitor (Phase 7 SRE Intelligence).

Models expected downtime and monthly SLO error-budget burn, quantifying MTTR acceleration
achieved when Hindsight identifies a KNOWN precedent.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.models.incident import IncidentModel
from backend.app.schemas.advanced import SLADowntimeEstimateResponse

SEVERITY_BASE_DOWNTIME_MINUTES = {
    "SEV1": 35.0,
    "SEV2": 18.0,
    "SEV3": 8.0,
    "SEV4": 2.0,
}


class SLADowntimeEstimator:
    """Calculates projected downtime and monthly SLO error-budget consumption."""

    async def estimate_sla_risk(
        self,
        session: AsyncSession,
        incident_id: str,
        slo_target_pct: float = 99.9,
    ) -> SLADowntimeEstimateResponse:
        """Estimate downtime minutes, error budget burn %, and SLA breach risk for an incident."""
        res = await session.execute(select(IncidentModel).where(IncidentModel.id == incident_id))
        incident = res.scalar_one_or_none()
        if not incident:
            raise ValueError(f"Incident '{incident_id}' not found")

        severity = incident.severity.value if hasattr(incident.severity, "value") else str(incident.severity)
        knowledge_class = (
            incident.knowledge_class.value
            if hasattr(incident.knowledge_class, "value")
            else str(incident.knowledge_class or "UNKNOWN")
        )
        state = incident.state.value if hasattr(incident.state, "value") else str(incident.state)

        # Monthly error budget over 30-day window (43,200 minutes)
        monthly_budget = round(max(0.01, 43200.0 * (100.0 - slo_target_pct) / 100.0), 2)

        base_downtime = SEVERITY_BASE_DOWNTIME_MINUTES.get(severity, 10.0)
        # Hindsight KNOWN precedent accelerates diagnosis and mitigation by 55%
        if knowledge_class == "KNOWN":
            est_downtime = base_downtime * 0.45
        elif knowledge_class == "RELATED":
            est_downtime = base_downtime * 0.75
        else:
            est_downtime = base_downtime

        if state in ("RESOLVED", "CLOSED"):
            est_downtime *= 0.80

        est_downtime = round(est_downtime, 2)
        budget_burned_pct = round((est_downtime / monthly_budget) * 100.0, 2)
        breach_imminent = budget_burned_pct >= 50.0

        if budget_burned_pct >= 75.0:
            sla_breach_risk = "CRITICAL"
        elif budget_burned_pct >= 40.0:
            sla_breach_risk = "HIGH"
        elif budget_burned_pct >= 15.0:
            sla_breach_risk = "MEDIUM"
        else:
            sla_breach_risk = "LOW"

        if knowledge_class == "KNOWN":
            mitigation = (
                f"Hindsight KNOWN precedent reduces projected {severity} downtime by 55% to {est_downtime}m. "
                f"Proceed with verified runbook and Supervisor approval gate."
            )
        else:
            mitigation = (
                f"High error-budget burn ({budget_burned_pct}% of {monthly_budget}m monthly budget). "
                f"Engage parallel specialist triage and confirm pre-action recovery snapshots."
            )

        return SLADowntimeEstimateResponse(
            incident_id=incident.id,
            service=incident.service,
            severity=severity,
            slo_target_pct=slo_target_pct,
            monthly_error_budget_minutes=monthly_budget,
            estimated_downtime_minutes=est_downtime,
            error_budget_consumed_pct=budget_burned_pct,
            sla_breach_risk=sla_breach_risk,
            breach_imminent=breach_imminent,
            mitigation_recommendation=mitigation,
        )


sla_estimator = SLADowntimeEstimator()
