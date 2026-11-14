# Hindsight Memory Integration Guide
**Service:** Hindsight Persistent Incident Memory Layer  
**SDK:** `hindsight-client` (v1.2.1)  
**Package:** `backend/app/services/memory/`  
**Phase:** Phase 1 (`P1-T01` / Spec Tasks `T-002`, `T-007`, `T-008`, `T-009`, `T-010`)  
**Status:** Verified & Operational (10/10 Tests Passing)  

---

## 1. Overview & Dual-Bank Architecture

The Cloud Infrastructure Incident Intelligence & Autonomous Recovery System utilizes **Hindsight** (`hindsight-client` Python SDK by Vectorize) as its persistent semantic and temporal incident memory engine.

To ensure institutional knowledge is grounded and to prevent hallucinations from unverified AI hypotheses contaminating production remediation, the system enforces strict physical **bank isolation**:

```
+----------------------------------------------------------------------------------------------------+
|                                    HINDSIGHT MEMORY SERVICE                                        |
+----------------------------------------------------------------------------------------------------+
                                      |                             |
                                      v                             v
           +-------------------------------------+       +-------------------------------------+
           |      `iir-verified` Bank            |       |    `iir-investigations` Bank        |
           | (HINDSIGHT_BANK_VERIFIED / BANK_ID) |       |  (HINDSIGHT_BANK_INVESTIGATIONS)    |
           +-------------------------------------+       +-------------------------------------+
           | Content: Human-confirmed root cause,|       | Content: Working AI hypotheses,     |
           | verified resolutions with recovery  |       | in-progress diagnostic findings,    |
           | evidence, confirmed failed fixes.   |       | unconfirmed incident telemetry.     |
           |                                     |       |                                     |
           | Gate: RetainGate PRECONDITION CHECK |       | Gate: Unrestricted Candidate Intake |
           | (State == CLOSED, Verified == PASSED|       |                                     |
           |  Human Confirmation != None)        |       |                                     |
           |                                     |       |                                     |
           | Provenance: VERIFIED                |       | Provenance: UNVERIFIED              |
           +-------------------------------------+       +-------------------------------------+
```

---

## 2. Verified `hindsight-client` (v1.2.1) SDK Signatures

During Task `T-002`, live runtime reflection was performed on `hindsight_client.Hindsight`. The verified API signatures are:

### 2.1 Initialization
```python
from hindsight_client import Hindsight

client = Hindsight(
    base_url="https://api.hindsight.vectorize.io",  # or local Docker: http://localhost:8888
    api_key="your-api-key",                        # optional bearer token
    timeout=300.0,
    user_agent=None,
    max_attempts=3
)
```

### 2.2 Retain (`retain` / `aretain`)
Stores natural language content and metadata into a bank:
```python
resp = await client.aretain(
    bank_id="iir-verified",
    content="[INC-2026-0001]...",                  # str or list[dict[str, Any]]
    tags=["k8s-sim", "checkout-api", "database"],  # list[str]
    context=None,
    document_id=None,
    metadata=None,                                 # dict[str, str]
    retain_async=False,                            # boolean async execution flag
    operation_id=None                              # optional custom operation ID
)
# Returns: RetainResponse(success=True, bank_id=..., items_count=..., var_async=..., operation_id=...)
```

### 2.3 Recall (`recall` / `arecall`)
Multi-strategy retrieval (semantic, BM25 keyword, temporal, and graph):
```python
resp = await client.arecall(
    bank_id="iir-verified",
    query="Postgres connection pool exhaustion checkout-api",
    budget="mid",                                  # "low", "mid", "high"
    max_tokens=4096,
    tags=None,
    trace=False
)
# Returns: RecallResponse(results=[RecallResult(id=..., text=..., type=..., scores=RecallScores(final=0.92, ...))])
```

### 2.4 Reflect (`reflect` / `areflect`)
Agentic reasoning synthesizing insights across memories:
```python
resp = await client.areflect(
    bank_id="iir-verified",
    query="Identify recurring causes of database pool saturation",
    budget="mid",                                  # "low", "mid", "high"
    context=None,
    response_schema=None
)
# Returns: ReflectResponse(text=..., based_on=ReflectBasedOn(memories=[ReflectFact(id=..., text=...)]))
```

---

## 3. RetainGate & Precondition Enforcement (`T-008`)

`RetainGate` (`backend/app/services/memory/retain_gate.py`) acts as the gatekeeper before any memory record can be written to `iir-verified`:

### Rules:
1. `record.state.upper() == "CLOSED"`: In-progress or escalated incidents are blocked.
2. `record.verification_status.upper() == "PASSED"`: Remediation must have passed post-action verification health checks.
3. `record.human_confirmation is not None`: Must contain the SRE's username, ISO-8601 timestamp, and confirmation notes.

Attempting to retain an incident that fails any of these criteria raises `UnverifiedMemoryRetentionError`.

### Content Hash Deduplication:
Before submitting to Hindsight, `record.compute_sha256()` computes a SHA-256 hash of the canonical bracketed representation. If an identical hash was already retained, `HindsightMemoryService` skips ingestion idempotently and returns `{"duplicate": True, "operation_id": existing_op}`.

---

## 4. Recall Bank Provenance Stamping (`T-009`)

When querying via `HindsightMemoryService.recall_similar_incidents(query, requesting_agent)`:
- Items retrieved from `iir-verified` are tagged with `provenance=MemoryProvenance.VERIFIED`.
- Items retrieved from `iir-investigations` are tagged with `provenance=MemoryProvenance.UNVERIFIED`.
- Canonical headers `[INC-YYYY-NNNN][provider=...][service=...][category=...][agent=...]` are parsed into typed attributes (`incident_id`, `service`, `categories`, `agent_id`).
- All specialist agents (e.g. `A03` Database, `A05` Config) can query across memories retained by any agent.

---

## 5. Multi-Signal Knowledge Classification (`T-010`)

`KnowledgeClassifier` (`backend/app/services/memory/classifier.py`) evaluates multiple retrieval signals to categorize an incoming incident:

| Knowledge Class | Overlap Threshold | Service Match | Verified Resolution? | Lifecycle Path |
|---|---|---|---|---|
| **KNOWN** | $\ge 0.50$ | `True` | `True` (Verified bank) | Path A: Fast-track diagnosis with cited historical resolution |
| **RELATED** | $\ge 0.25$ | Any (`True`/`False`) | `False` (or unverified bank) | Path B1: Compare cross-service patterns or AI hypotheses |
| **UNKNOWN** | $< 0.25$ or 0 items | Any | Any | Path B2: Full deep-dive diagnostics; honest report of novel pattern |

---

## 6. Offline Testing with `FakeHindsightClient`

For local unit testing and automated CI runs, `FakeHindsightClient` (`backend/app/services/memory/fake_client.py`) provides an in-memory test double:
- Implements `retain`, `aretain`, `recall`, `arecall`, `reflect`, `areflect`, `create_bank`.
- Matches the official Pydantic models: `RetainResponse`, `RecallResponse`, `RecallResult` (with `RecallScores(final=...)`), and `ReflectResponse`.
- Supports error simulation:
  - `fake_client.simulate_timeout = True` triggers `TimeoutError`.
  - `fake_client.simulate_error = True` triggers `RuntimeError`.
- `HindsightMemoryService` supports `fail_open=True` to gracefully return an empty `RecallResponse` during provider outages.

---

## 7. Golden Sample Memories (`sample_memories.py`)

Three golden incident fixtures are provided for seeding demo and replay scenarios:
1. `INC-2026-0001` (Verified): PostgreSQL Connection Pool Exhaustion on `checkout-api` caused by `DB_POOL_MAX` lowered to 20 in deploy `7f3a`. Resolution: `kubectl rollout undo`. Failed attempt: Pod restart.
2. `INC-2026-0002` (Verified): Redis Cache Eviction Spike on `cart-service`. Resolution: `volatile-lru` policy + memory bump to 4GB.
3. `INC-2026-0003` (Unverified): Intermittent CoreDNS lookup latency on `payment-gateway`. State: `INVESTIGATING`.

