"""Domain diagnostic tool handlers package exporting all 43 Risk Level 0 tools."""

from backend.app.services.tools.diagnostics.config_deploy import (
    get_cicd_pipeline_status,
    get_config_diff,
    get_deployment_history,
    get_iam_change_log,
)
from backend.app.services.tools.diagnostics.database import (
    get_connection_counts,
    get_database_disk_usage,
    get_replication_lag,
    query_slow_query_log,
    view_locks_and_deadlocks,
)
from backend.app.services.tools.diagnostics.dependency import (
    calculate_error_propagation,
    get_client_retry_configs,
    get_service_dependency_graph,
    query_distributed_traces,
)
from backend.app.services.tools.diagnostics.k8s import (
    check_image_registry,
    kubectl_describe,
    kubectl_get,
    kubectl_get_events,
    kubectl_logs,
)
from backend.app.services.tools.diagnostics.metrics import (
    get_autoscaler_state,
    get_quota_utilization,
    get_throttle_metrics,
    get_traffic_metrics,
)
from backend.app.services.tools.diagnostics.monitoring import (
    check_prometheus_scrape_health,
    detect_metric_gaps,
    group_deduplicate_alerts,
    query_alertmanager_history,
)
from backend.app.services.tools.diagnostics.network import (
    describe_route_tables,
    describe_security_groups,
    query_vpc_flow_logs,
    run_dns_lookup,
    run_traceroute_ping,
)
from backend.app.services.tools.diagnostics.security_diag import (
    check_access_key_age,
    detect_impossible_travel,
    get_waf_ddos_metrics,
    query_auth_logs,
)
from backend.app.services.tools.diagnostics.server import (
    get_hypervisor_health,
    get_instance_status,
    get_system_metrics,
    read_dmesg_logs,
)
from backend.app.services.tools.diagnostics.storage import (
    check_io_errors,
    get_backup_status,
    get_storage_replication_status,
    get_volume_usage,
)

__all__ = [
    # Server & VM (A01)
    "get_instance_status",
    "get_system_metrics",
    "read_dmesg_logs",
    "get_hypervisor_health",
    # Network (A02)
    "run_dns_lookup",
    "run_traceroute_ping",
    "describe_route_tables",
    "describe_security_groups",
    "query_vpc_flow_logs",
    # Database (A03)
    "get_connection_counts",
    "query_slow_query_log",
    "view_locks_and_deadlocks",
    "get_replication_lag",
    "get_database_disk_usage",
    # Kubernetes (A04)
    "kubectl_get",
    "kubectl_describe",
    "kubectl_logs",
    "kubectl_get_events",
    "check_image_registry",
    # Config & Deploy (A05)
    "get_deployment_history",
    "get_config_diff",
    "get_iam_change_log",
    "get_cicd_pipeline_status",
    # Traffic & Resource (A06)
    "get_traffic_metrics",
    "get_autoscaler_state",
    "get_quota_utilization",
    "get_throttle_metrics",
    # Storage (A07)
    "get_volume_usage",
    "check_io_errors",
    "get_backup_status",
    "get_storage_replication_status",
    # Security (A08)
    "query_auth_logs",
    "detect_impossible_travel",
    "check_access_key_age",
    "get_waf_ddos_metrics",
    # Cascading & Dependency (A09)
    "get_service_dependency_graph",
    "query_distributed_traces",
    "calculate_error_propagation",
    "get_client_retry_configs",
    # Monitoring & Alert (A10)
    "query_alertmanager_history",
    "group_deduplicate_alerts",
    "check_prometheus_scrape_health",
    "detect_metric_gaps",
]
