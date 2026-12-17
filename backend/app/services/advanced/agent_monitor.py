"""Agent Behavior & Drift Monitoring Service (Feature F16).

Inspects historical AgentReportModel and FindingModel telemetry to detect rising
specialist failure rates or confidence degradation.
"""

from typing import Dict, List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.models.report import AgentReportModel, FindingModel
from backend.app.schemas.advanced import AgentBehaviorMetric, AgentBehaviorReportResponse


class AgentBehaviorMonitor:
    """Monitors reliability, failure rates, and confidence drift across specialist agents."""

    async def evaluate_fleet_behavior(self, session: AsyncSession) -> AgentBehaviorReportResponse:
        """Compute per-agent behavioral telemetry and flag drift anomalies."""
        rep_res = await session.execute(select(AgentReportModel))
        reports = list(rep_res.scalars().all())

        fnd_res = await session.execute(select(FindingModel))
        findings = list(fnd_res.scalars().all())

        stats: Dict[str, Dict[str, int]] = {}
        confidences: Dict[str, List[float]] = {}

        for rep in reports:
            entry = stats.setdefault(rep.agent_id, {"total": 0, "complete": 0, "failed": 0})
            entry["total"] += 1
            if rep.status == "COMPLETE":
                entry["complete"] += 1
            elif rep.status == "FAILED":
                entry["failed"] += 1

            if isinstance(rep.hypotheses, list):
                for hyp in rep.hypotheses:
                    if isinstance(hyp, dict) and "confidence" in hyp:
                        confidences.setdefault(rep.agent_id, []).append(float(hyp["confidence"]))

        for fnd in findings:
            confidences.setdefault(fnd.agent_id, []).append(float(fnd.confidence))
            if fnd.agent_id not in stats:
                stats[fnd.agent_id] = {"total": 0, "complete": 0, "failed": 0}

        metrics: List[AgentBehaviorMetric] = []
        fleet_degraded = False

        for agent_id in sorted(stats.keys()):
            s = stats[agent_id]
            total = s["total"]
            completed = s["complete"]
            failed = s["failed"]
            failure_rate = round(failed / total, 4) if total > 0 else 0.0

            confs = confidences.get(agent_id, [])
            avg_conf = round(sum(confs) / len(confs), 2) if confs else (0.0 if failed > 0 else 1.0)

            anomaly_notes: List[str] = []
            if failure_rate >= 0.30:
                anomaly_notes.append(f"High failure rate detected ({failure_rate * 100:.1f}% >= 30%)")
            elif failure_rate > 0.0:
                anomaly_notes.append(f"Non-zero failure rate observed ({failure_rate * 100:.1f}%)")

            if avg_conf < 0.45:
                anomaly_notes.append(f"Low diagnostic confidence ({avg_conf:.2f} < 0.45)")
            elif avg_conf < 0.65:
                anomaly_notes.append(f"Moderate diagnostic confidence dip ({avg_conf:.2f} < 0.65)")

            if failure_rate >= 0.30 or avg_conf < 0.45:
                drift_status = "DRIFT_DETECTED"
                fleet_degraded = True
            elif failure_rate > 0.0 or avg_conf < 0.65:
                drift_status = "WATCH"
            else:
                drift_status = "HEALTHY"

            metrics.append(
                AgentBehaviorMetric(
                    agent_id=agent_id,
                    total_reports=total,
                    completed_reports=completed,
                    failed_reports=failed,
                    failure_rate=failure_rate,
                    avg_confidence=avg_conf,
                    drift_status=drift_status,
                    anomaly_notes=anomaly_notes,
                )
            )

        return AgentBehaviorReportResponse(
            evaluated_agents=len(metrics),
            overall_fleet_health="DEGRADED" if fleet_degraded else "HEALTHY",
            agents=metrics,
        )


agent_behavior_monitor = AgentBehaviorMonitor()
