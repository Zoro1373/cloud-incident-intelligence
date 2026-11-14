# Incident Data Model

PostgreSQL is the **system of record** [CONFIRMED: Hindsight does not replace it]. JSON schemas below are the wire/agent formats (Pydantic models in implementation). Names are **[RECOMMENDED]**.

## 1. Entity overview
```mermaid
erDiagram
  INCIDENT ||--o{ AGENT_REPORT : has
  INCIDENT ||--o{ FINDING : has
  INCIDENT ||--o{ ACTION : has
  ACTION ||--o| APPROVAL : requires
  ACTION ||--o{ RECOVERY_POINT : protected_by
  INCIDENT ||--o{ AUDIT_RECORD : logs
  INCIDENT ||--o| POSTMORTEM : produces
  INCIDENT ||--o{ MEMORY_SYNC : tracks
```

## 2. Incident
| Field | Type | Notes |
|-------|------|-------|
| `id` | text `INC-YYYY-NNNN` | PK |
| `created_at`, `updated_at` | timestamptz | |
| `source` | enum `ALERT`,`ENGINEER`,`PREDICTION` | |
| `title`, `description` | text | external text → untrusted |
| `cloud_provider` | text | e.g. aws, gcp, azure, k8s-sim |
| `service`, `environment` | text | |
| `categories[]` | enum (10 domains) | multi-label |
| `severity` | enum `SEV1..SEV4` | |
| `state` | enum (see lifecycle) | |
| `knowledge_class` | enum `KNOWN`,`RELATED`,`UNKNOWN` | + `knowledge_signals` jsonb |
| `symptoms[]` | text[] | |
| `root_cause_status` | enum `UNKNOWN`,`SUSPECTED`,`CONFIRMED` | |
| `root_cause_summary` | text | |
| `resolution_summary` | text | |
| `verification_status` | enum `NOT_RUN`,`PASSED`,`FAILED` | |
| `human_confirmation` | jsonb (user, time, note) | gate for verified retention |

## 3. Finding (inside AgentReport)
```json
{
  "id": "FND-0193",
  "agent": "A03",
  "kind": "CONFIRMED_FACT | SUSPECTED_CAUSE | AI_HYPOTHESIS",
  "statement": "Postgres connections at 100/100 since 14:02 UTC",
  "evidence": [{"tool_call_id": "TC-881", "excerpt_sha256": "…", "excerpt": "max_connections reached"}],
  "confidence": 0.92,
  "time_range": {"from": "2026-11-14T14:02:00Z", "to": null},
  "disproved_by": null
}
```
Rule: `CONFIRMED_FACT` requires ≥1 evidence item from a tool call.

## 4. AgentReport
```json
{
  "schema_version": "1.0",
  "incident_id": "INC-2026-0042",
  "agent": "A03",
  "status": "COMPLETE | PARTIAL | FAILED",
  "findings": ["FND-0193"],
  "hypotheses": [{"statement": "…", "confidence": 0.6, "would_be_disproved_by": "…"}],
  "proposed_actions": [ {"…ActionProposal…"} ],
  "could_not_verify": ["replica lag (permission denied)"],
  "memory_candidates": [{"text": "…", "status": "AI_HYPOTHESIS"}]
}
```

## 5. ActionProposal / Action
| Field | Notes |
|-------|-------|
| `id` `ACT-…`, `incident_id`, `proposed_by` (agent) | |
| `tool`, `parameters` (jsonb) | schema-validated per tool |
| `target_resources[]` | provider-qualified IDs |
| `rationale`, `evidence_refs[]` | |
| `risk_level` 0–3 | set by SUP, never by agent |
| `idempotency_key` | |
| `recovery_mechanism` | enum `SNAPSHOT`,`BACKUP`,`STATE_EXPORT`,`REVERSE_OPERATION`,`NONE_DOCUMENTED` |
| `status` | `PROPOSED`,`DENIED`,`AWAITING_APPROVAL`,`APPROVED`,`EXECUTING`,`SUCCEEDED`,`FAILED`,`ROLLED_BACK`,`HALTED` |
| `parameters_hash` | binds approval to exact parameters |

## 6. Approval
`id APR-…`, `action_id`, `requested_at`, `approver_user`, `decision` (`APPROVED`/`REJECTED`/`EXPIRED`), `decided_at`, `comment`, `parameters_hash` (must equal action's), `expires_at`, `additional_confirmation` (for L3, e.g. typed resource name).

## 7. RecoveryPoint
`id SNP-…`, `action_id`, `resource`, `type`, `captured_at`, `location`, `checksum`, `verified_restorable` (bool), `restore_tested_at`.

## 8. Audit record (append-only)
`seq` (bigserial), `ts`, `actor` (user/agent/supervisor/system), `event_type`, `incident_id`, `action_id`, `payload` jsonb (redacted), `prev_hash`, `hash` = SHA-256(prev_hash ‖ canonical payload). Application DB role has `INSERT` only; periodic hash anchor exported outside the DB (TBD: where).

## 9. Memory sync tracker
`incident_id`, `bank`, `status` (`PENDING`,`RETAINED`,`FAILED`), `retained_at`, `hindsight_operation_id` (if async), `content_sha256` — lets us retry safely and prove what was sent.

## 10. Other tables
`users`, `roles`, `agent_identities`, `tool_calls` (tool, args, result hash, duration), `postmortems`, `alerts` (raw, dedupe key), `policy_versions`.

Related: [AGENT_COMMUNICATION.md](AGENT_COMMUNICATION.md), [API_SPECIFICATION.md](API_SPECIFICATION.md).
