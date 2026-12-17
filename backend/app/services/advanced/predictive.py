"""Predictive Failure Detection Engine (Feature F12).

Computes linear metric slopes, projects time-to-threshold breaches, and queries Hindsight
persistent memory to recommend preventive actions before outages occur.
"""

from typing import List, Optional
from backend.app.schemas.advanced import (
    MetricSample,
    PredictiveAlertResponse,
    PredictiveCheckRequest,
)
from backend.app.services.memory.client import HindsightMemoryService


class PredictiveFailureDetector:
    """Trend-based early-warning detector backed by Hindsight preventive memory."""

    @staticmethod
    def _infer_category(metric_name: str) -> str:
        m = metric_name.lower()
        if any(k in m for k in ("db", "pool", "conn", "postgres", "sql", "redis")):
            return "database"
        if any(k in m for k in ("cpu", "rps", "latency", "traffic", "hpa", "throttle")):
            return "traffic"
        if any(k in m for k in ("disk", "storage", "volume", "pvc", "iops")):
            return "storage"
        if any(k in m for k in ("mem", "oom", "pod", "restart", "kube")):
            return "kubernetes"
        if any(k in m for k in ("dns", "packet", "net", "drop", "latency_ms")):
            return "network"
        return "monitoring"

    @staticmethod
    def _compute_linear_slope(samples: List[MetricSample]) -> float:
        """Compute ordinary least-squares slope in units per minute (oldest -> newest)."""
        if len(samples) < 2:
            return 0.0

        # Sort oldest (highest timestamp_minutes_ago) to newest (lowest timestamp_minutes_ago)
        ordered = sorted(samples, key=lambda s: s.timestamp_minutes_ago, reverse=True)
        xs = [-float(s.timestamp_minutes_ago) for s in ordered]
        ys = [float(s.value) for s in ordered]

        n = len(xs)
        mean_x = sum(xs) / n
        mean_y = sum(ys) / n

        denom = sum((x - mean_x) ** 2 for x in xs)
        if denom == 0.0:
            return 0.0

        numer = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
        return round(numer / denom, 4)

    async def evaluate_trend(
        self,
        request: PredictiveCheckRequest,
        memory_service: HindsightMemoryService,
    ) -> PredictiveAlertResponse:
        """Analyze metric slope, estimate minutes to threshold, and attach Hindsight matches."""
        ordered = sorted(request.samples, key=lambda s: s.timestamp_minutes_ago, reverse=True)
        current_value = float(ordered[-1].value)
        slope = self._compute_linear_slope(ordered)
        predicted_category = self._infer_category(request.metric_name)

        minutes_to_threshold: Optional[float] = None
        if current_value >= request.threshold:
            minutes_to_threshold = 0.0
            risk_level = "IMMINENT_FAILURE"
        elif slope > 0:
            minutes_to_threshold = round((request.threshold - current_value) / slope, 2)
            if minutes_to_threshold <= 30.0:
                risk_level = "IMMINENT_FAILURE"
            elif minutes_to_threshold <= 120.0:
                risk_level = "ELEVATED"
            else:
                risk_level = "NORMAL"
        else:
            risk_level = "NORMAL"

        # Query Hindsight for historical precedents
        query = f"{request.service} {request.metric_name} {predicted_category} saturation"
        recalled = await memory_service.recall_similar_incidents(
            query=query,
            requesting_agent="ORCH",
            include_investigations=True,
            top_k=3,
            fail_open=True,
        )

        hindsight_matches: List[str] = []
        for item in recalled.items:
            tag = item.incident_id or item.memory_id
            snippet = item.content.splitlines()[1] if len(item.content.splitlines()) > 1 else item.content[:100]
            hindsight_matches.append(f"[{item.provenance.value}] {tag}: {snippet}")

        if risk_level == "IMMINENT_FAILURE":
            action = (
                f"IMMEDIATE PREVENTIVE ACTION for {request.service}: '{request.metric_name}' trending at "
                f"+{slope}/min toward threshold {request.threshold}. Inspect recent config diffs and scale/mitigate before breach."
            )
        elif risk_level == "ELEVATED":
            action = (
                f"PROACTIVE WATCH for {request.service}: '{request.metric_name}' projected to reach "
                f"{request.threshold} in {minutes_to_threshold} min. Schedule capacity review."
            )
        else:
            action = f"Baseline healthy for {request.service} ({request.metric_name}); continue passive monitoring."

        return PredictiveAlertResponse(
            service=request.service,
            metric_name=request.metric_name,
            current_value=current_value,
            threshold=request.threshold,
            slope_per_minute=slope,
            minutes_to_threshold=minutes_to_threshold,
            risk_level=risk_level,
            predicted_category=predicted_category,
            hindsight_preventive_matches=hindsight_matches,
            recommended_preventive_action=action,
        )


predictive_detector = PredictiveFailureDetector()
