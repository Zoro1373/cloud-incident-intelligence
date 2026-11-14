"""Sample Historical Incident Records for Memory Seeding and Demo Scenarios.

Provides realistic golden incident records aligning with DEMO_SCENARIOS.md
and a seeding utility for populating Hindsight memory banks.
"""

from typing import List
from backend.app.schemas.memory import HumanConfirmation, IncidentMemoryRecord
from backend.app.services.memory.client import HindsightMemoryService

# Scenario 1 & 6: Historical Postgres Connection Pool Exhaustion (Verified & Closed)
SAMPLE_INCIDENT_POSTGRES = IncidentMemoryRecord(
    incident_id="INC-2026-0001",
    title="PostgreSQL Connection Pool Exhaustion on checkout-api",
    cloud_provider="k8s-sim",
    service="checkout-api",
    environment="staging",
    categories=["database", "config"],
    severity="SEV2",
    state="CLOSED",
    verification_status="PASSED",
    symptoms=[
        "HTTP 503 Service Unavailable on /checkout endpoint",
        "FATAL: remaining connection slots are reserved for non-replication superuser connections",
        "Connection pool saturation reached 100/100 connections",
    ],
    root_cause_summary=(
        "DB_POOL_MAX was lowered from 100 to 20 in deployment revision 7f3a; "
        "consequent retry storm from cart-service overwhelmed database pool."
    ),
    resolution_summary=(
        "Rollout undo of deploy 7f3a; restored DB_POOL_MAX to 100. "
        "Postgres connection usage stabilized below 35% and error rate dropped < 0.1% for 15 minutes."
    ),
    failed_attempts=[
        "Restarted checkout-api pods; pool refilled to 100% within 45 seconds with zero recovery effect."
    ],
    agent_id="ORCH",
    human_confirmation=HumanConfirmation(
        user="sre_lead",
        timestamp="2026-11-02T15:30:00Z",
        notes="Rollout undo confirmed as effective fix; recovery verified via stability window.",
    ),
)

# Scenario 2: Redis Cache Eviction Spike (Verified & Closed)
SAMPLE_INCIDENT_REDIS = IncidentMemoryRecord(
    incident_id="INC-2026-0002",
    title="Redis Cache Eviction Spike on cart-service",
    cloud_provider="k8s-sim",
    service="cart-service",
    environment="staging",
    categories=["database", "traffic"],
    severity="SEV3",
    state="CLOSED",
    verification_status="PASSED",
    symptoms=[
        "Redis eviction rate spiked 500% above baseline",
        "p99 latency on cart operations jumped from 20ms to 450ms",
        "OOMKilled events detected on cache pods",
    ],
    root_cause_summary=(
        "Redis maxmemory policy was set to noeviction with TTL misconfiguration on cart sessions."
    ),
    resolution_summary=(
        "Updated Redis ConfigMap with maxmemory-policy volatile-lru and increased memory limit to 4GB. "
        "Eviction rate normalized and latency returned to 18ms."
    ),
    failed_attempts=[
        "Manual FLUSHDB provided only 10 minutes of relief before cache was saturated again."
    ],
    agent_id="A03",
    human_confirmation=HumanConfirmation(
        user="database_admin",
        timestamp="2026-11-05T11:00:00Z",
        notes="Volatile-lru verified stable over 24h period.",
    ),
)

# Scenario 3: Intermittent DNS Latency (Unverified Working Hypothesis)
SAMPLE_INCIDENT_DNS = IncidentMemoryRecord(
    incident_id="INC-2026-0003",
    title="Intermittent DNS lookup latency in payment-gateway",
    cloud_provider="k8s-sim",
    service="payment-gateway",
    environment="staging",
    categories=["network"],
    severity="SEV3",
    state="INVESTIGATING",
    verification_status="NOT_RUN",
    symptoms=[
        "CoreDNS query latency > 500ms",
        "Intermittent NXDOMAIN and connection timeout resolving external payment endpoints",
    ],
    root_cause_summary=(
        "Suspected CoreDNS autoscale pod limit throttled by cluster CPU limits."
    ),
    resolution_summary="Pending diagnostic investigation.",
    failed_attempts=[],
    agent_id="A02",
    human_confirmation=None,
)

SAMPLE_MEMORIES: List[IncidentMemoryRecord] = [
    SAMPLE_INCIDENT_POSTGRES,
    SAMPLE_INCIDENT_REDIS,
    SAMPLE_INCIDENT_DNS,
]


async def seed_sample_memories(service: HindsightMemoryService) -> dict:
    """Seed sample historical memories into Hindsight verified and investigation banks."""
    verified_results = []
    investigation_results = []

    # 1. Retain verified incidents
    for incident in [SAMPLE_INCIDENT_POSTGRES, SAMPLE_INCIDENT_REDIS]:
        res = await service.retain_verified_incident(incident)
        verified_results.append(res)

    # 2. Retain unverified working hypothesis into investigations bank
    res_inv = await service.retain_investigation_finding(SAMPLE_INCIDENT_DNS)
    investigation_results.append(res_inv)

    return {
        "verified_retained": len(verified_results),
        "investigations_retained": len(investigation_results),
        "details": {
            "verified": verified_results,
            "investigations": investigation_results,
        },
    }
