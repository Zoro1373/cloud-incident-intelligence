"""Risk Level 0 Diagnostic Tools for A06 Traffic & Resource Specialist."""

from typing import Any, Dict


def get_traffic_metrics(params: Dict[str, Any]) -> Dict[str, Any]:
    """Reports RPS, P50/P95/P99 latency (ms), and HTTP 5xx/429 error rates."""
    target = params.get("target") or params.get("service") or "checkout-api"
    window = params.get("window", "15m")

    # Simulate realistic traffic metrics under stress
    is_stress = any(s in target.lower() for s in ["checkout", "gateway", "ingress", "api"])
    rps = 4850.0 if is_stress else 320.0
    p50 = 120.0 if is_stress else 15.0
    p95 = 1420.0 if is_stress else 45.0
    p99 = 3800.0 if is_stress else 85.0
    rate_5xx = 24.6 if is_stress else 0.05
    rate_429 = 12.3 if is_stress else 0.0

    return {
        "service": target,
        "window": window,
        "requests_per_second": rps,
        "latency_p50_ms": p50,
        "latency_p95_ms": p95,
        "latency_p99_ms": p99,
        "http_5xx_error_rate_pct": rate_5xx,
        "http_429_rate_limit_pct": rate_429,
        "status": "SURGE_DETECTED" if is_stress else "HEALTHY",
    }


def get_autoscaler_state(params: Dict[str, Any]) -> Dict[str, Any]:
    """Reports HPA current replicas vs maxReplicas and scaling constraints."""
    target = params.get("target") or params.get("service") or "checkout-api"

    is_limited = any(s in target.lower() for s in ["checkout", "payment", "api"])

    return {
        "hpa_name": f"{target}-hpa",
        "current_replicas": 10 if is_limited else 3,
        "desired_replicas": 18 if is_limited else 3,
        "min_replicas": 2,
        "max_replicas": 10 if is_limited else 10,
        "cpu_utilization_current_pct": 94 if is_limited else 42,
        "cpu_utilization_target_pct": 70,
        "memory_utilization_current_pct": 88 if is_limited else 55,
        "scaling_limited": is_limited,
        "scaling_reason": (
            "HPA reached maxReplicas cap (10) while CPU utilization (94%) exceeds target threshold (70%)"
            if is_limited
            else "Replicas within normal scaling boundaries"
        ),
    }


def get_quota_utilization(params: Dict[str, Any]) -> Dict[str, Any]:
    """Reports regional cloud CPU/IP/load-balancer quota consumption."""
    region = params.get("region", "us-east-1")

    return {
        "region": region,
        "vcpu_quota_limit": 64,
        "vcpu_current_usage": 64,
        "vcpu_quota_exhausted": True,
        "elastic_ip_limit": 20,
        "elastic_ip_usage": 18,
        "alb_limit": 5,
        "alb_usage": 4,
        "quota_status": "CRITICAL_CAPACITY_LIMIT_REACHED",
        "recommendation": "Request regional quota increase or redirect traffic to secondary region",
    }


def get_throttle_metrics(params: Dict[str, Any]) -> Dict[str, Any]:
    """Reports API gateway / rate-limiter throttling counts and burst token depletion."""
    target = params.get("target") or params.get("service") or "checkout-api"

    return {
        "service": target,
        "throttled_requests_per_sec": 420,
        "token_bucket_status": "DEPLETED",
        "burst_capacity": 1000,
        "current_available_tokens": 0,
        "rate_limit_policy": "ip_sliding_window_100_per_min",
        "rejection_status": "HTTP 429 Too Many Requests actively enforced on excess traffic",
    }

