"""Server & VM Diagnostic Tools for Specialist Agent A01 (Risk Level 0)."""

from typing import Any, Dict


async def get_instance_status(parameters: Dict[str, Any]) -> str:
    """Retrieve virtual machine status checks and hypervisor health."""
    target = parameters.get("target") or parameters.get("instance_id") or "i-0123456789abcdef0"
    return (
        f"Instance Status for {target}:\n"
        "Instance ID: i-0123456789abcdef0\n"
        "Type: c5.2xlarge (8 vCPU, 16 GiB RAM)\n"
        "State: RUNNING (Status Checks: 1/2 passing - Instance Reachability Failed)\n"
        "Uptime: 18 days, 4 hours\n"
        "Hypervisor: AWS Nitro / KVM\n"
        "System Check: PASS, Instance Check: FAIL"
    )


async def get_system_metrics(parameters: Dict[str, Any]) -> str:
    """Report CPU utilization, memory pressure, iowait, and swap metrics."""
    target = parameters.get("target") or "host-node-primary"
    return (
        f"Host System Metrics for {target}:\n"
        "CPU Utilization: 94.2% (steal: 28.4%, iowait: 18.2%, user: 45.1%, sys: 2.5%)\n"
        "Memory: 15.8 GiB / 16.0 GiB (98.7% used, free: 210 MiB)\n"
        "Swap: 2.0 GiB / 2.0 GiB (100% full - severe swap thrashing)\n"
        "Load Average: 14.8, 12.2, 9.4 (CPU core count: 8)\n"
        "Disk I/O latency: 142ms p99"
    )


async def read_dmesg_logs(parameters: Dict[str, Any]) -> str:
    """Inspect Linux kernel dmesg ring buffer for OOM events or driver faults."""
    target = parameters.get("target") or "host-node-primary"
    return (
        f"Kernel Ring Buffer (dmesg) for {target}:\n"
        "[158932.124] Out of memory: Kill process 14820 (checkout-api) score 892 or sacrifice child\n"
        "[158932.125] Killed process 14820 (checkout-api) total-vm:4128400kB, anon-rss:1984200kB, file-rss:0kB\n"
        "[158932.126] oom_reaper: reaped process 14820 (checkout-api), now anon-rss:0kB\n"
        "[158932.130] kernel: page allocation failure: order:0, mode:0x14000c0(GFP_KERNEL)\n"
        "[158932.135] CPU: 2 PID: 14820 Comm: checkout-api Not tainted 6.1.0-21-amd64"
    )


async def get_hypervisor_health(parameters: Dict[str, Any]) -> str:
    """Report physical hypervisor health and noisy neighbor CPU steal metrics."""
    target = parameters.get("target") or "host-node-primary"
    return (
        f"Hypervisor Host Health for {target}:\n"
        "Hypervisor Host: node-compute-rack-4b\n"
        "Status: DEGRADED (Noisy neighbor CPU steal detected on physical socket 0)\n"
        "Steal time: 28.4% (Threshold: 5.0%)\n"
        "Live Migration: Eligible\n"
        "Recommended action: Migrate instance i-0123456789abcdef0 or drain and isolate host node."
    )

