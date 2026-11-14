"""Network Diagnostic Tools for Specialist Agent A02 (Risk Level 0)."""

from typing import Any, Dict


async def run_dns_lookup(parameters: Dict[str, Any]) -> str:
    """Execute internal DNS resolution query and measure response latency."""
    target = parameters.get("target") or parameters.get("domain") or "checkout.internal"
    symptom_hint = str(parameters.get("symptom_hint", "")).lower()

    if any(w in symptom_hint or w in str(parameters).lower() for w in ["dns", "nxdomain", "blackhole", "cni"]):
        return (
            f"DNS Query: {target}\n"
            "Resolver: 10.96.0.10:53 (CoreDNS cluster-dns)\n"
            "Status: NXDOMAIN\n"
            "Latency: 2840ms (timeout on upstream resolver)\n"
            f"Error: CoreDNS upstream forward blackhole or NXDOMAIN for {target}\n"
            "Records returned: None"
        )
    return (
        f"DNS Query: {target}\n"
        "Resolver: 10.96.0.10:53\n"
        "Status: NOERROR\n"
        "Latency: 1.4ms\n"
        f"Answers: {target} -> 10.244.1.84 (TTL 30)"
    )


async def run_traceroute_ping(parameters: Dict[str, Any]) -> str:
    """Trace route hops and ping latency to target network host."""
    target = parameters.get("target") or parameters.get("host") or "rds-postgres.internal"
    return (
        f"Traceroute to {target} (10.0.4.88), 30 hops max, 60 byte packets:\n"
        " 1  10.244.0.1 (gateway) 0.412 ms  0.380 ms  0.395 ms\n"
        " 2  10.0.1.1 (vpc-router) 1.120 ms  1.085 ms  1.104 ms\n"
        " 3  * * * (Request timed out)\n"
        " 4  * * * (Request timed out)\n"
        "Packet Loss: 100% loss at hop 3 (bridge between application tier and database subnet)."
    )


async def describe_route_tables(parameters: Dict[str, Any]) -> str:
    """Inspect VPC subnet routing tables for missing or blackholed routes."""
    target = parameters.get("target") or parameters.get("subnet_id") or "subnet-prod-backend-1a"
    return (
        f"VPC Route Table for Subnet {target} (RouteTableId: rtb-0812345678abcdef0):\n"
        "Routes:\n"
        "  - DestinationCIDR: 10.0.0.0/16, Target: local, Status: ACTIVE\n"
        "  - DestinationCIDR: 0.0.0.0/0, Target: igw-0123456789abcdef0, Status: ACTIVE\n"
        "  - DestinationCIDR: 10.0.4.0/24, Target: blackhole, Status: BLACKHOLE (Gateway route target deleted or detached)\n"
        "CRITICAL ANOMALY: Route to database subnet 10.0.4.0/24 points to blackhole target!"
    )


async def describe_security_groups(parameters: Dict[str, Any]) -> str:
    """Describe ingress and egress security group firewall rules."""
    target = parameters.get("target") or "backend-rds-sg"
    return (
        f"Security Group Configuration for {target} (sg-0987654321fedcba0):\n"
        "Ingress Rules:\n"
        "  - Protocol: TCP, Port: 5432, Source: 10.0.2.0/24 (app-tier), Status: ALLOW\n"
        "Egress Rules:\n"
        "  - Protocol: ALL, Port: ALL, Destination: 0.0.0.0/0, Status: ALLOW\n"
        "Recent Deny Metrics: 0 dropped packets on port 5432 in last 15 minutes."
    )


async def query_vpc_flow_logs(parameters: Dict[str, Any]) -> str:
    """Query VPC flow logs for rejected network connection attempts."""
    target = parameters.get("target") or "eni-0123456789"
    return (
        f"VPC Flow Log Samples on {target} (last 10 minutes):\n"
        "2026-11-14T14:02:10Z src=10.0.2.14 dst=10.0.4.88 port=5432 packets=44 bytes=2640 action=REJECT\n"
        "2026-11-14T14:02:11Z src=10.0.2.15 dst=10.0.4.88 port=5432 packets=28 bytes=1680 action=REJECT\n"
        "2026-11-14T14:02:12Z src=10.0.2.14 dst=10.0.4.88 port=5432 packets=36 bytes=2160 action=REJECT\n"
        "Summary: 86.4% of packets to destination subnet were REJECTED due to blackholed route."
    )

