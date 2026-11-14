"""Risk Level 0 Diagnostic Tools for A07 Storage Specialist."""

from typing import Any, Dict


def get_volume_usage(params: Dict[str, Any]) -> Dict[str, Any]:
    """Reports PVC / disk mount usage, free space, and inode consumption."""
    target = params.get("target") or params.get("mount_point") or "/var/lib/postgresql/data"

    is_exhausted = any(s in target.lower() for s in ["postgres", "data", "log", "var", "checkout"])

    used_pct = 98.4 if is_exhausted else 48.0
    free_gb = 1.6 if is_exhausted else 52.0
    total_gb = 100.0

    return {
        "mount_point": target,
        "device": "/dev/nvme0n1p1",
        "filesystem_type": "ext4",
        "total_gb": total_gb,
        "used_gb": round(total_gb * (used_pct / 100.0), 1),
        "free_gb": free_gb,
        "used_percent": used_pct,
        "inode_used_percent": 94.2 if is_exhausted else 28.5,
        "status": "CRITICAL_DISK_PRESSURE" if is_exhausted else "NORMAL",
        "top_consumers": [
            "pg_wal (42.0 GB)",
            "postgresql.log (38.0 GB)",
            "base_data (18.4 GB)",
        ],
    }


def check_io_errors(params: Dict[str, Any]) -> Dict[str, Any]:
    """Reports block device IOPS saturation, read/write latency spikes, and kernel I/O errors."""
    device = params.get("device", "nvme0n1")

    return {
        "device": device,
        "iops_current": 3000,
        "iops_provisioned_max": 3000,
        "utilization_pct": 99.8,
        "read_latency_ms": 48.2,
        "write_latency_ms": 184.6,
        "queue_length": 64,
        "kernel_io_errors": 14,
        "last_kernel_error": "blk_update_request: I/O error, dev nvme0n1, sector 4892019 op 0x1:(WRITE)",
        "throttled_by_ebs_burst_depletion": True,
    }


def get_backup_status(params: Dict[str, Any]) -> Dict[str, Any]:
    """Reports latest volume snapshot and database backup completion timestamps and checksums."""
    target = params.get("target") or "checkout-postgres-pvc"

    return {
        "target_volume": target,
        "latest_snapshot_id": "snap-08a9b2c3d4e5f601a",
        "status": "COMPLETED",
        "completed_at": "2026-11-14T02:00:00Z",
        "snapshot_size_gb": 94.2,
        "checksum_sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        "restorable": True,
        "point_in_time_recovery_available": True,
    }


def get_storage_replication_status(params: Dict[str, Any]) -> Dict[str, Any]:
    """Reports cross-AZ volume sync health and dirty block backlog."""
    volume = params.get("volume", "vol-0123456789abcdef0")

    return {
        "volume_id": volume,
        "primary_az": "us-east-1a",
        "replica_az": "us-east-1b",
        "replication_state": "IN_SYNC",
        "lag_bytes": 4194304,
        "dirty_blocks_backlog": 120,
        "sync_latency_ms": 3.2,
        "healthy": True,
    }

