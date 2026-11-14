"""Comprehensive Test Suite for Hindsight Persistent Memory Integration (Phase 1).

Tests:
1. Retaining verified, human-confirmed incidents into iir-verified bank.
2. RetainGate validation blocking unclosed or unverified incidents.
3. Content SHA-256 deduplication.
4. Recall bank provenance tagging (VERIFIED vs. UNVERIFIED).
5. Cross-agent memory sharing.
6. Reflect agentic synthesis returning advisory hypotheses.
7. KnowledgeClassifier KNOWN classification.
8. KnowledgeClassifier RELATED classification.
9. KnowledgeClassifier UNKNOWN classification.
10. API timeout/error resilience and secret safety.
"""

import pytest
from backend.app.core.config import settings
from backend.app.schemas.memory import (
    HumanConfirmation,
    IncidentMemoryRecord,
    MemoryProvenance,
)
from backend.app.services.memory import (
    FakeHindsightClient,
    HindsightMemoryService,
    HindsightServiceError,
    KnowledgeClassifier,
    RetainGate,
    SAMPLE_INCIDENT_DNS,
    SAMPLE_INCIDENT_POSTGRES,
    SAMPLE_INCIDENT_REDIS,
    UnverifiedMemoryRetentionError,
    seed_sample_memories,
)


@pytest.fixture
def fake_client():
    """Fixture providing a fresh FakeHindsightClient instance."""
    return FakeHindsightClient(base_url="http://localhost:8888")


@pytest.fixture
def memory_service(fake_client):
    """Fixture providing HindsightMemoryService backed by FakeHindsightClient."""
    gate = RetainGate()
    return HindsightMemoryService(client=fake_client, retain_gate=gate)


@pytest.mark.asyncio
async def test_retain_verified_incident_success(memory_service, fake_client):
    """Verify a closed, verified, human-confirmed incident is retained into iir-verified."""
    result = await memory_service.retain_verified_incident(SAMPLE_INCIDENT_POSTGRES)

    assert result["success"] is True
    assert result["duplicate"] is False
    assert result["bank_id"] == "iir-verified"
    assert result["incident_id"] == "INC-2026-0001"

    # Verify physical storage in fake client
    stored = fake_client.banks["iir-verified"]
    assert len(stored) == 1
    assert "[INC-2026-0001]" in stored[0]["content"]
    assert "checkout-api" in stored[0]["content"]
    assert "rollout undo" in stored[0]["content"].lower()


@pytest.mark.asyncio
async def test_retain_gate_blocks_unverified_incident(memory_service):
    """Verify RetainGate rejects incidents with state != CLOSED or missing human confirmation."""
    # 1. Reject incident in INVESTIGATING state with no human confirmation
    with pytest.raises(UnverifiedMemoryRetentionError) as exc_info:
        await memory_service.retain_verified_incident(SAMPLE_INCIDENT_DNS)
    assert "must be 'CLOSED'" in str(exc_info.value)

    # 2. Reject incident with CLOSED state but FAILED verification
    failed_record = SAMPLE_INCIDENT_POSTGRES.model_copy(update={"verification_status": "FAILED"})
    with pytest.raises(UnverifiedMemoryRetentionError) as exc_info:
        await memory_service.retain_verified_incident(failed_record)
    assert "verification_status is 'FAILED'" in str(exc_info.value)

    # 3. Reject incident with CLOSED state, PASSED verification, but missing human confirmation
    no_confirm_record = SAMPLE_INCIDENT_POSTGRES.model_copy(update={"human_confirmation": None})
    with pytest.raises(UnverifiedMemoryRetentionError) as exc_info:
        await memory_service.retain_verified_incident(no_confirm_record)
    assert "missing mandatory human confirmation" in str(exc_info.value)


@pytest.mark.asyncio
async def test_retain_deduplication_sha256(memory_service, fake_client):
    """Verify retaining the exact same incident twice skips duplicate ingestion idempotently."""
    res1 = await memory_service.retain_verified_incident(SAMPLE_INCIDENT_POSTGRES)
    assert res1["success"] is True
    assert res1["duplicate"] is False

    res2 = await memory_service.retain_verified_incident(SAMPLE_INCIDENT_POSTGRES)
    assert res2["success"] is True
    assert res2["duplicate"] is True
    assert res2["operation_id"] == res1["operation_id"]

    # Storage should contain exactly 1 entry
    assert len(fake_client.banks["iir-verified"]) == 1


@pytest.mark.asyncio
async def test_recall_provenance_tagging(memory_service):
    """Verify recalled memories are accurately tagged with VERIFIED vs UNVERIFIED provenance."""
    await seed_sample_memories(memory_service)

    # Query matching verified Postgres incident
    resp_verified = await memory_service.recall_similar_incidents(
        query="Postgres connection pool exhaustion checkout-api",
        requesting_agent="ORCH",
    )
    assert resp_verified.verified_count >= 1
    top_item = resp_verified.items[0]
    assert top_item.provenance == MemoryProvenance.VERIFIED
    assert top_item.incident_id == "INC-2026-0001"

    # Query matching unverified DNS incident in iir-investigations
    resp_unverified = await memory_service.recall_similar_incidents(
        query="CoreDNS lookup latency payment-gateway",
        requesting_agent="ORCH",
    )
    assert resp_unverified.unverified_count >= 1
    dns_item = next(it for it in resp_unverified.items if it.incident_id == "INC-2026-0003")
    assert dns_item.provenance == MemoryProvenance.UNVERIFIED
    assert dns_item.bank_id == "iir-investigations"


@pytest.mark.asyncio
async def test_cross_agent_memory_access(memory_service):
    """Verify a memory stored by ORCH / Config Agent can be recalled by A03 Database Agent."""
    await seed_sample_memories(memory_service)

    # Agent A03 queries for connection exhaustion
    recall_resp = await memory_service.recall_similar_incidents(
        query="PostgreSQL connection pool exhaustion",
        requesting_agent="A03",
    )

    assert len(recall_resp.items) > 0
    item = recall_resp.items[0]
    assert item.incident_id == "INC-2026-0001"
    # Agent provenance shows originally authored by ORCH
    assert item.agent_id == "ORCH"
    assert item.service == "checkout-api"


@pytest.mark.asyncio
async def test_reflect_synthesis_over_multiple_incidents(memory_service):
    """Verify reflect_on_incidents synthesizes across memories and returns advisory hypothesis."""
    await seed_sample_memories(memory_service)

    reflect_resp = await memory_service.reflect_on_incidents(
        query="Identify common causes of database saturation",
        budget="mid",
    )

    assert reflect_resp.is_advisory_hypothesis is True
    assert len(reflect_resp.synthesis_text) > 0
    assert "checkout-api" in reflect_resp.synthesis_text or "connection pool" in reflect_resp.synthesis_text
    assert len(reflect_resp.sources) > 0


@pytest.mark.asyncio
async def test_knowledge_classifier_known_incident(memory_service):
    """Verify repeat failure pattern is classified as KNOWN with verified resolution."""
    await seed_sample_memories(memory_service)

    recalled = await memory_service.recall_similar_incidents(
        query="PostgreSQL connection pool exhaustion checkout-api 503",
        requesting_agent="ORCH",
    )

    classifier = KnowledgeClassifier()
    result = classifier.classify_incident(
        title="PostgreSQL Connection Pool Full on checkout-api",
        service="checkout-api",
        category="database",
        symptoms=[
            "HTTP 503 Service Unavailable",
            "FATAL: remaining connection slots are reserved",
            "Connection pool saturation reached 100/100",
        ],
        recalled=recalled,
    )

    assert result.knowledge_class == "KNOWN"
    assert result.service_match is True
    assert result.has_verified_resolution is True
    assert result.confidence >= 0.70
    assert "INC-2026-0001" in result.matched_incident_ids


@pytest.mark.asyncio
async def test_knowledge_classifier_related_incident(memory_service):
    """Verify partial match or matching unverified memory is classified as RELATED."""
    await seed_sample_memories(memory_service)

    # 1. Matching symptom on DIFFERENT service (payment-service instead of checkout-api)
    recalled_pool = await memory_service.recall_similar_incidents(
        query="PostgreSQL connection pool exhaustion",
        requesting_agent="ORCH",
    )
    classifier = KnowledgeClassifier()
    result_diff_service = classifier.classify_incident(
        title="Postgres pool exhausted on inventory-api",
        service="inventory-api",
        category="database",
        symptoms=["connection slots are reserved", "pool at 100/100 connections"],
        recalled=recalled_pool,
    )
    assert result_diff_service.knowledge_class == "RELATED"

    # 2. Matching unverified investigation item (INC-2026-0003 DNS)
    recalled_dns = await memory_service.recall_similar_incidents(
        query="CoreDNS lookup latency payment-gateway",
        requesting_agent="ORCH",
    )
    result_unverified = classifier.classify_incident(
        title="CoreDNS latency on payment-gateway",
        service="payment-gateway",
        category="network",
        symptoms=["CoreDNS query latency > 500ms", "Intermittent NXDOMAIN"],
        recalled=recalled_dns,
    )
    assert result_unverified.knowledge_class == "RELATED"
    assert result_unverified.has_verified_resolution is False


@pytest.mark.asyncio
async def test_knowledge_classifier_unknown_incident(memory_service):
    """Verify novel problem with zero matching memories is classified as UNKNOWN."""
    await seed_sample_memories(memory_service)

    recalled = await memory_service.recall_similar_incidents(
        query="Calico CNI BGP peer down vxlan routing failure",
        requesting_agent="ORCH",
    )

    classifier = KnowledgeClassifier()
    result = classifier.classify_incident(
        title="Calico CNI BGP connection dropped",
        service="kube-system",
        category="network",
        symptoms=["BGP connection reset by peer", "vxlan.calico tunnel degraded"],
        recalled=recalled,
    )

    assert result.knowledge_class == "UNKNOWN"
    assert result.has_verified_resolution is False
    assert result.symptom_overlap_score < 0.25


@pytest.mark.asyncio
async def test_api_timeout_and_secret_safety(memory_service, fake_client):
    """Verify simulated Hindsight timeout is handled gracefully and never leaks API key."""
    fake_client.simulate_timeout = True

    # 1. Strict mode should raise HindsightServiceError
    with pytest.raises(HindsightServiceError) as exc_info:
        await memory_service.recall_similar_incidents(
            query="test timeout",
            fail_open=False,
        )
    err_str = str(exc_info.value)
    assert "timeout" in err_str.lower() or "timed out" in err_str.lower()
    # Ensure Hindsight API key never leaks
    secret_key = settings.HINDSIGHT_API_KEY.get_secret_value()
    assert secret_key not in err_str

    # 2. Fail-open mode should return empty degraded RecallResponse without raising
    degraded_resp = await memory_service.recall_similar_incidents(
        query="test fail open",
        fail_open=True,
    )
    assert degraded_resp.items == []
    assert degraded_resp.verified_count == 0
    assert degraded_resp.unverified_count == 0
