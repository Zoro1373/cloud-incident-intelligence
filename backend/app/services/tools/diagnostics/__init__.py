"""Domain diagnostic tool handlers package."""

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
from backend.app.services.tools.diagnostics.k8s import (
    check_image_registry,
    kubectl_describe,
    kubectl_get,
    kubectl_get_events,
    kubectl_logs,
)
from backend.app.services.tools.diagnostics.network import (
    describe_route_tables,
    describe_security_groups,
    query_vpc_flow_logs,
    run_dns_lookup,
    run_traceroute_ping,
)
from backend.app.services.tools.diagnostics.server import (
    get_hypervisor_health,
    get_instance_status,
    get_system_metrics,
    read_dmesg_logs,
)

__all__ = [
    # Database (A03)
    "get_connection_counts",
    "query_slow_query_log",
    "view_locks_and_deadlocks",
    "get_replication_lag",
    "get_database_disk_usage",
    # K8s (A04)
    "kubectl_get",
    "kubectl_describe",
    "kubectl_logs",
    "kubectl_get_events",
    "check_image_registry",
    # Network (A02)
    "run_dns_lookup",
    "run_traceroute_ping",
    "describe_route_tables",
    "describe_security_groups",
    "query_vpc_flow_logs",
    # Server (A01)
    "get_instance_status",
    "get_system_metrics",
    "read_dmesg_logs",
    "get_hypervisor_health",
    # Config (A05)
    "get_deployment_history",
    "get_config_diff",
    "get_iam_change_log",
    "get_cicd_pipeline_status",
]
