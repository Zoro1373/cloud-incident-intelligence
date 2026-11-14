"""Deterministic Tool Risk Classification Policy Table (Levels 0-3).

Enforces strict, monotonic safety where deterministic policies override LLM proposals.
An LLM or specialist agent proposal can raise caution, but can NEVER downgrade
the deterministic policy risk level.
"""

from typing import Dict, Optional

# Complete Deterministic Risk Classification Matrix
DETERMINISTIC_TOOL_RISK_TABLE: Dict[str, int] = {
    # --- Level 0: Read-Only Diagnostics (Strictly Read-Only, 0 blast radius) ---
    # Server & VM (A01)
    "get_instance_status": 0,
    "get_system_metrics": 0,
    "read_dmesg_logs": 0,
    "get_hypervisor_health": 0,
    # Network (A02)
    "run_dns_lookup": 0,
    "run_traceroute_ping": 0,
    "describe_route_tables": 0,
    "describe_security_groups": 0,
    "query_vpc_flow_logs": 0,
    # Database (A03)
    "get_connection_counts": 0,
    "query_slow_query_log": 0,
    "view_locks_and_deadlocks": 0,
    "get_replication_lag": 0,
    "get_database_disk_usage": 0,
    # Kubernetes (A04)
    "kubectl_get": 0,
    "kubectl_describe": 0,
    "kubectl_logs": 0,
    "kubectl_get_events": 0,
    "check_image_registry": 0,
    # Config & Deploy (A05)
    "get_deployment_history": 0,
    "get_config_diff": 0,
    "get_iam_change_log": 0,
    "get_cicd_pipeline_status": 0,
    # Traffic & Resource (A06)
    "get_traffic_metrics": 0,
    "get_autoscaler_state": 0,
    "get_quota_utilization": 0,
    "get_throttle_metrics": 0,
    # Storage (A07)
    "get_volume_usage": 0,
    "check_io_errors": 0,
    "get_backup_status": 0,
    "get_storage_replication_status": 0,
    # Security (A08)
    "query_auth_logs": 0,
    "detect_impossible_travel": 0,
    "check_access_key_age": 0,
    "get_waf_ddos_metrics": 0,
    # Cascading & Dependency (A09)
    "get_service_dependency_graph": 0,
    "query_distributed_traces": 0,
    "calculate_error_propagation": 0,
    "get_client_retry_configs": 0,
    # Monitoring & Alert (A10)
    "query_alertmanager_history": 0,
    "group_deduplicate_alerts": 0,
    "check_prometheus_scrape_health": 0,
    "detect_metric_gaps": 0,
    # --- Level 1: Low-Risk Reversible Actions ---
    "restart_stateless_pod": 1,
    "flush_dns_cache": 1,
    "silence_duplicate_symptom_alerts": 1,
    "restart_prometheus_scrape_target": 1,
    "rotate_and_truncate_logs": 1,
    "kill_idle_connections": 1,
    # --- Level 2: Disruptive Reversible Actions (Require Engineer Approval & Recovery Point) ---
    "kubectl_rollout_undo": 2,
    "patch_pod_memory_limit": 2,
    "revert_route_table": 2,
    "reboot_vm_instance": 2,
    "drain_and_migrate_node": 2,
    "revert_configmap_revision": 2,
    "adjust_hpa_max_replicas": 2,
    "enable_rate_limit_policy": 2,
    "expand_persistent_volume": 2,
    "block_malicious_ip_waf": 2,
    "enable_circuit_breaker_and_backoff": 2,
    "adjust_db_connection_pool": 2,
    # --- Level 3: High-Impact / Destructive Actions (Require Security Approver & Typed Confirmation) ---
    "trigger_db_failover": 3,
    "restore_volume_snapshot": 3,
    "revert_iam_policy": 3,
    "revoke_iam_access_key": 3,
    "delete_persistent_volume": 3,
}


def evaluate_deterministic_risk_level(
    tool_name: str,
    proposed_risk_level: Optional[int] = None,
    recovery_mechanism: Optional[str] = None,
    environment: str = "dev",
) -> int:
    """Evaluate deterministic risk level enforcing monotonic safety.

    Rules:
    1. Look up policy level from DETERMINISTIC_TOOL_RISK_TABLE; unknown tools default to Level 3.
    2. If recovery_mechanism is 'NONE_DOCUMENTED', force Level 3.
    3. Production environment elevates Level 1 actions to Level 2 (requiring approval).
    4. Monotonic constraint: final_level = max(policy_level, proposed_risk_level or 0).
       An agent can suggest caution, but can NEVER lower the deterministic policy risk level.
    """
    # 1. Look up baseline risk level from table (unknown tools default to Level 3)
    policy_level = DETERMINISTIC_TOOL_RISK_TABLE.get(tool_name, 3)

    # 2. Check recovery mechanism; irreversible actions require highest safeguards
    if recovery_mechanism and str(recovery_mechanism).upper() in ("NONE_DOCUMENTED", "NONE"):
        policy_level = 3

    # 3. Environment modifier: Level 1 in production becomes Level 2 (approval required)
    if environment.lower() == "production" and policy_level == 1:
        policy_level = 2

    # 4. Monotonic safety: agent can elevate risk level, but never downgrade it
    final_level = max(policy_level, proposed_risk_level or 0)

    # Cap to valid range [0, 3]
    return max(0, min(3, final_level))

