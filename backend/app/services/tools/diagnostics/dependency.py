"""Risk Level 0 Diagnostic Tools for A09 Cascading Failure & Dependency Specialist."""

from typing import Any, Dict


def get_service_dependency_graph(params: Dict[str, Any]) -> Dict[str, Any]:
    """Reports upstream/downstream call topology and critical paths."""
    service = params.get("service") or params.get("target") or "checkout-api"

    return {
        "root_service": service,
        "upstream_callers": ["api-gateway", "mobile-bff"],
        "downstream_dependencies": ["postgres-db", "payment-service", "inventory-service"],
        "critical_path": ["api-gateway", "checkout-api", "postgres-db"],
        "topology_depth": 3,
        "is_leaf_node": False,
        "dependency_health": {
            "api-gateway": "DEGRADED (503 spikes)",
            "checkout-api": "CRITICAL (connection pool exhausted)",
            "postgres-db": "SATURATED (max_connections reached)",
            "payment-service": "HEALTHY",
            "inventory-service": "HEALTHY",
        },
    }


def query_distributed_traces(params: Dict[str, Any]) -> Dict[str, Any]:
    """Reports OpenTelemetry trace spans, identifying which downstream span originated the latency/error cascade."""
    service = params.get("service") or "checkout-api"
    incident_id = params.get("incident_id", "INC-CURRENT")

    return {
        "trace_id": f"4bf92f3577b34da6a3ce929d0e0e4736-{incident_id}",
        "root_span": {
            "service": "api-gateway",
            "operation": "POST /api/v1/checkout",
            "duration_ms": 4200.0,
            "status_code": 503,
        },
        "child_spans": [
            {
                "span_id": "sp-gateway-to-checkout",
                "service": "checkout-api",
                "duration_ms": 4180.0,
                "status_code": 503,
                "error": "HTTP 503 Service Unavailable",
            },
            {
                "span_id": "sp-checkout-to-db",
                "service": "postgres-db",
                "duration_ms": 4050.0,
                "status": "TIMEOUT",
                "error": "connection acquisition timeout: connection pool exhausted (20/20 active)",
            },
        ],
        "originating_span_id": "sp-checkout-to-db",
        "cascade_root_cause_service": "postgres-db",
        "cascade_patient_zero_error": "Connection acquisition timeout in postgres-db",
    }


def calculate_error_propagation(params: Dict[str, Any]) -> Dict[str, Any]:
    """Reports error amplification factor across service hops due to aggressive retries."""
    service = params.get("service") or "checkout-api"

    return {
        "origin_service": "postgres-db",
        "amplified_service": service,
        "source_error_rate_pct": 12.0,
        "upstream_amplified_error_rate_pct": 60.0,
        "amplification_factor": 5.0,
        "propagation_mechanism": "Synchronous unjittered retries on 503 responses amplified downstream request volume by 5.0x",
        "retry_storm_confirmed": True,
        "hops": [
            {"from": "checkout-api", "to": "postgres-db", "retries_per_failed_req": 5},
            {"from": "api-gateway", "to": "checkout-api", "retries_per_failed_req": 3},
        ],
    }


def get_client_retry_configs(params: Dict[str, Any]) -> Dict[str, Any]:
    """Reports HTTP/gRPC client timeout and retry settings."""
    client = params.get("client") or "checkout-api -> postgres-db"

    return {
        "client_channel": client,
        "max_retries": 5,
        "backoff_policy": "FIXED",
        "backoff_duration_ms": 0,
        "jitter_enabled": False,
        "timeout_ms": 5000,
        "circuit_breaker_enabled": False,
        "circuit_breaker_state": "DISABLED",
        "vulnerability_analysis": (
            "Vulnerability confirmed: Client uses 5 immediate retries with 0ms backoff and no circuit breaker, "
            "causing catastrophic retry storm during downstream database saturation."
        ),
    }

