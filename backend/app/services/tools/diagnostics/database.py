"""Database Diagnostic Tools for Specialist Agent A03 (Risk Level 0)."""

from typing import Any, Dict


async def get_connection_counts(parameters: Dict[str, Any]) -> str:
    """Report active, idle, and max database connection pool metrics."""
    target = parameters.get("target") or parameters.get("service") or "rds-postgres"
    symptom_hint = str(parameters.get("symptom_hint", "")).lower()

    # Detect if pool exhaustion scenario applies
    is_exhaustion = any(w in symptom_hint or w in str(parameters).lower() for w in ["503", "pool", "connection", "checkout", "postgres", "rds"])

    if is_exhaustion:
        return (
            f"Target Database: {target} (engine: PostgreSQL 16)\n"
            "active_connections: 100\n"
            "idle_connections: 0\n"
            "max_connections: 100\n"
            "reserved_superuser_connections: 3\n"
            "waiting_clients: 48\n"
            "pool_saturation_percentage: 100.0%\n"
            "status: POOL_EXHAUSTED\n"
            "connection_state_distribution: {'active': 98, 'idle_in_transaction': 2, 'waiting': 48}"
        )
    return (
        f"Target Database: {target} (engine: PostgreSQL 16)\n"
        "active_connections: 22\n"
        "idle_connections: 8\n"
        "max_connections: 100\n"
        "waiting_clients: 0\n"
        "pool_saturation_percentage: 22.0%\n"
        "status: HEALTHY"
    )


async def query_slow_query_log(parameters: Dict[str, Any]) -> str:
    """Retrieve slow query and database error logs."""
    target = parameters.get("target") or parameters.get("service") or "rds-postgres"
    return (
        f"Database Error & Slow Query Log for {target}:\n"
        "2026-11-14T14:01:45Z [rds-postgres] LOG: connection received: host=10.0.4.12 port=54322\n"
        "2026-11-14T14:02:00Z [rds-postgres] FATAL: remaining connection slots are reserved for non-replication superuser connections\n"
        "2026-11-14T14:02:01Z [rds-postgres] DETAIL: database has reached max_connections limit (100)\n"
        "2026-11-14T14:02:05Z [rds-postgres] WARNING: pg_stat_activity shows 48 queries queued in pooler waiting for backend slot\n"
        "Query excerpt: SELECT id, status, total FROM orders WHERE customer_id = $1 (duration: 4800ms)"
    )


async def view_locks_and_deadlocks(parameters: Dict[str, Any]) -> str:
    """View active table/row locks and deadlock chains."""
    target = parameters.get("target") or parameters.get("service") or "rds-postgres"
    return (
        f"Lock State for {target}:\n"
        "Active Locks: 12 ExclusiveLock, 86 RowShareLock, 0 Deadlocks detected\n"
        "Blocked queries: 14 sessions blocked waiting on lock acquisition\n"
        "Oldest transaction age: 4m 12s"
    )


async def get_replication_lag(parameters: Dict[str, Any]) -> str:
    """Report streaming replication lag across read replicas."""
    target = parameters.get("target") or parameters.get("service") or "rds-postgres"
    return (
        f"Replication Status for {target}:\n"
        "Replication Role: Primary\n"
        "Replicas connected: 2 (read-replica-01, read-replica-02)\n"
        "Replication lag (ms): 4.2ms\n"
        "Replication lag (bytes): 128 bytes\n"
        "Replication status: HEALTHY_IN_SYNC"
    )


async def get_database_disk_usage(parameters: Dict[str, Any]) -> str:
    """Report tablespace and WAL storage volume utilization."""
    target = parameters.get("target") or parameters.get("service") or "rds-postgres"
    return (
        f"Disk Space Utilization for {target}:\n"
        "Tablespace: pg_default\n"
        "Allocated: 500 GB\n"
        "Used: 142 GB (28.4% utilization)\n"
        "WAL size: 8.4 GB\n"
        "Disk status: HEALTHY"
    )

