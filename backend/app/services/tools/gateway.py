"""Read-Only Diagnostic Tool Gateway with strict per-agent allow-lists and parameter validation."""

import hashlib
import re
import uuid
from typing import Any, Callable, Dict, Optional, Set

from backend.app.services.llm.prompts import wrap_untrusted_data
from backend.app.services.tools.redaction import redact_tool_output


class UnauthorizedToolAccessError(Exception):
    """Raised when an agent attempts to execute an unpermitted tool outside its allow-list."""
    pass


class ToolParameterValidationError(Exception):
    """Raised when tool arguments contain dangerous shell injection characters or malformed types."""
    pass


class ToolExecutionError(Exception):
    """Raised when tool execution fails unexpectedly."""
    pass


# Strict Risk Level 0 Diagnostic Tool Allow-List mapping per agent
AGENT_TOOL_ALLOWLIST: Dict[str, Set[str]] = {
    "ORCH": set(),  # Strictly forbidden from directly invoking infrastructure tools
    "A01": {
        "get_instance_status",
        "get_system_metrics",
        "read_dmesg_logs",
        "get_hypervisor_health",
    },
    "A02": {
        "run_dns_lookup",
        "run_traceroute_ping",
        "describe_route_tables",
        "describe_security_groups",
        "query_vpc_flow_logs",
    },
    "A03": {
        "get_connection_counts",
        "query_slow_query_log",
        "view_locks_and_deadlocks",
        "get_replication_lag",
        "get_database_disk_usage",
    },
    "A04": {
        "kubectl_get",
        "kubectl_describe",
        "kubectl_logs",
        "kubectl_get_events",
        "check_image_registry",
    },
    "A05": {
        "get_deployment_history",
        "get_config_diff",
        "get_iam_change_log",
        "get_cicd_pipeline_status",
    },
    "A06": {
        "get_traffic_metrics",
        "get_autoscaler_state",
        "get_quota_utilization",
        "get_throttle_metrics",
    },
    "A07": {
        "get_volume_usage",
        "check_io_errors",
        "get_backup_status",
        "get_storage_replication_status",
    },
    "A08": {
        "query_auth_logs",
        "detect_impossible_travel",
        "check_access_key_age",
        "get_waf_ddos_metrics",
    },
    "A09": {
        "get_service_dependency_graph",
        "query_distributed_traces",
        "calculate_error_propagation",
        "get_client_retry_configs",
    },
    "A10": {
        "query_alertmanager_history",
        "group_deduplicate_alerts",
        "check_prometheus_scrape_health",
        "detect_metric_gaps",
    },
}

# Regex to detect shell metacharacters and command chainers
SHELL_INJECTION_PATTERN = re.compile(r"(;|&&|\||`|\$\(|\n\s*\w+)")


def _validate_parameters_recursively(params: Any) -> None:
    """Validate that parameters do not contain shell injection sequences."""
    if isinstance(params, str):
        if SHELL_INJECTION_PATTERN.search(params):
            raise ToolParameterValidationError(
                f"Dangerous shell metacharacters detected in parameter value: '{params}'"
            )
    elif isinstance(params, dict):
        for k, v in params.items():
            _validate_parameters_recursively(k)
            _validate_parameters_recursively(v)
    elif isinstance(params, (list, tuple, set)):
        for item in params:
            _validate_parameters_recursively(item)


class ToolGateway:
    """Gateway through which specialist agents execute read-only Risk Level 0 diagnostic tools."""

    def __init__(self) -> None:
        self._custom_handlers: Dict[str, Callable] = {}
        self._register_diagnostic_handlers()

    def _register_diagnostic_handlers(self) -> None:
        """Register the default specialized diagnostic tool implementations."""
        from backend.app.services.tools.diagnostics import (
            check_image_registry,
            describe_route_tables,
            describe_security_groups,
            get_cicd_pipeline_status,
            get_config_diff,
            get_connection_counts,
            get_database_disk_usage,
            get_deployment_history,
            get_hypervisor_health,
            get_iam_change_log,
            get_instance_status,
            get_replication_lag,
            get_system_metrics,
            kubectl_describe,
            kubectl_get,
            kubectl_get_events,
            kubectl_logs,
            query_slow_query_log,
            query_vpc_flow_logs,
            read_dmesg_logs,
            run_dns_lookup,
            run_traceroute_ping,
            view_locks_and_deadlocks,
        )

        for fn in [
            check_image_registry,
            describe_route_tables,
            describe_security_groups,
            get_cicd_pipeline_status,
            get_config_diff,
            get_connection_counts,
            get_database_disk_usage,
            get_deployment_history,
            get_hypervisor_health,
            get_iam_change_log,
            get_instance_status,
            get_replication_lag,
            get_system_metrics,
            kubectl_describe,
            kubectl_get,
            kubectl_get_events,
            kubectl_logs,
            query_slow_query_log,
            query_vpc_flow_logs,
            read_dmesg_logs,
            run_dns_lookup,
            run_traceroute_ping,
            view_locks_and_deadlocks,
        ]:
            self._custom_handlers[fn.__name__] = fn

    def register_tool_handler(self, tool_name: str, handler: Callable) -> None:
        """Register a custom diagnostic execution callback."""
        self._custom_handlers[tool_name] = handler

    async def invoke_tool(
        self,
        agent_id: str,
        tool_name: str,
        parameters: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Validate agent authorization, check parameter safety, execute tool, and return redacted output."""
        parameters = parameters or {}

        # 1. Authorize agent for requested tool
        if agent_id not in AGENT_TOOL_ALLOWLIST:
            raise UnauthorizedToolAccessError(f"Unknown agent identifier: '{agent_id}'")

        if tool_name not in AGENT_TOOL_ALLOWLIST[agent_id]:
            raise UnauthorizedToolAccessError(
                f"Agent '{agent_id}' is not authorized to invoke tool '{tool_name}'. "
                f"Allowed tools: {sorted(list(AGENT_TOOL_ALLOWLIST[agent_id]))}"
            )

        # 2. Check for shell injection sequences in parameters
        _validate_parameters_recursively(parameters)

        # 3. Execute tool (custom handler or simulated telemetry)
        try:
            if tool_name in self._custom_handlers:
                handler = self._custom_handlers[tool_name]
                import inspect
                if inspect.iscoroutinefunction(handler):
                    raw_output = await handler(parameters)
                else:
                    raw_output = handler(parameters)
            else:
                raw_output = self._default_simulated_telemetry(agent_id, tool_name, parameters)
        except Exception as exc:
            raise ToolExecutionError(f"Tool '{tool_name}' failed during execution: {str(exc)}") from exc

        # 4. Redact credentials and keys
        redacted_output = redact_tool_output(str(raw_output))

        # 5. Compute SHA-256 excerpt hash for evidence binding
        excerpt_sha256 = hashlib.sha256(redacted_output.encode("utf-8")).hexdigest()

        # 6. Wrap untrusted output inside strict prompt boundaries
        wrapped_output = wrap_untrusted_data(label=f"{agent_id}:{tool_name}", raw_content=redacted_output)

        tool_call_id = f"TC-{uuid.uuid4().hex[:8]}"

        return {
            "tool_call_id": tool_call_id,
            "tool_name": tool_name,
            "agent_id": agent_id,
            "risk_level": 0,
            "output": wrapped_output,
            "raw_output": redacted_output,
            "excerpt_sha256": excerpt_sha256,
        }

    def _default_simulated_telemetry(
        self, agent_id: str, tool_name: str, parameters: Dict[str, Any]
    ) -> str:
        """Provide realistic, safe simulated telemetry for diagnostic specialists."""
        target = parameters.get("target") or parameters.get("service") or parameters.get("pod") or "default"

        if tool_name == "get_connection_counts":
            return (
                f"Target: {target}\n"
                "active_connections: 100\n"
                "max_connections: 100\n"
                "status: POOL_EXHAUSTED\n"
                "waiting_clients: 54\n"
                "pool_saturation_percentage: 100.0%"
            )
        elif tool_name == "get_config_diff":
            return (
                f"Target: {target}\n"
                "Comparing current deploy revision 7f3a against previous 7f39:\n"
                "- DB_POOL_MAX: 100\n"
                "+ DB_POOL_MAX: 20\n"
                "Author: deploy-bot, Timestamp: 14:00:00Z"
            )
        elif tool_name == "kubectl_get":
            return (
                f"NAME: {target}-7f3a-x8z\n"
                "READY: 0/1\n"
                "STATUS: CrashLoopBackOff\n"
                "RESTARTS: 6\n"
                "AGE: 18m"
            )
        elif tool_name == "kubectl_logs":
            return (
                f"Logs for {target}:\n"
                "2026-11-14T14:02:00Z [ERROR] connection pool exhausted (max=20)\n"
                "2026-11-14T14:02:01Z [FATAL] could not connect to postgres server: too many clients already"
            )
        elif tool_name == "run_dns_lookup":
            return f"DNS Lookup {target}: NXDOMAIN or route blackhole detected on internal resolver."
        elif tool_name == "get_traffic_metrics":
            return f"RPS: 1420 req/s, Error Rate: 18.4% (503 Service Unavailable), Latency p99: 4500ms"
        elif tool_name == "get_service_dependency_graph":
            return f"Dependency graph for {target}: frontend -> checkout-api -> postgres-db (LATENCY SPIKE at checkout-api)"
        elif tool_name == "query_alertmanager_history":
            return f"Alert: HighHttp5xxRate on {target}, Triggered: 14:02:10Z, Active: True"

        return f"Diagnostic tool '{tool_name}' executed for agent '{agent_id}' with parameters: {parameters}. Status: OK."

