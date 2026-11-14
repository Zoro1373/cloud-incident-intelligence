# API Specification (v1, draft)

Base path `/api/v1`. JSON. Auth: bearer token (JWT, TBD IdP). Every response includes `request_id`. Schemas referenced from [INCIDENT_DATA_MODEL.md](INCIDENT_DATA_MODEL.md).

## Endpoints
| Method | Path | Role | Purpose |
|--------|------|------|---------|
| POST | `/incidents` | engineer | Submit incident (human report) |
| POST | `/webhooks/alertmanager` | system (HMAC) | Alert intake |
| GET | `/incidents` | viewer | List/filter |
| GET | `/incidents/{id}` | viewer | Detail incl. state, classification, knowledge class |
| GET | `/incidents/{id}/reports` | viewer | Agent reports |
| GET | `/incidents/{id}/assessment` | viewer | Consolidated assessment + conflicts |
| GET | `/incidents/{id}/events` | viewer | SSE/WebSocket stream (`/ws/incidents/{id}`) |
| GET | `/incidents/{id}/memory` | viewer | Recalled items with verification labels |
| GET | `/actions/{id}` | viewer | Action, risk level, recovery point |
| GET | `/approvals?status=pending` | engineer | Approval queue |
| POST | `/approvals/{id}/decision` | engineer / security_approver | Approve/reject |
| POST | `/incidents/{id}/stop` | engineer | Per-incident emergency stop |
| POST | `/system/stop` | admin | Global emergency stop |
| POST | `/incidents/{id}/confirm-resolution` | engineer | Human confirmation of root cause & fix (gates retention) |
| GET | `/incidents/{id}/postmortem` | viewer | Draft/final post-mortem |
| GET | `/audit?incident_id=` | security_approver | Audit records |
| GET | `/analytics/summary` | viewer | MTTR, recurrence, category counts |
| GET | `/health`, `/health/dependencies` | public/ops | Liveness, Hindsight/DB/LLM status |

## Key schemas
```json
// POST /incidents
{ "title": "Checkout 503s", "description": "…", "service": "checkout-api",
  "environment": "staging", "cloud_provider": "k8s-sim", "severity_hint": "SEV2" }
// 202
{ "incident_id": "INC-2026-0042", "state": "RECEIVED", "request_id": "…" }
```
```json
// POST /approvals/{id}/decision
{ "decision": "APPROVED", "comment": "Checked diff", "parameters_hash": "sha256:…",
  "confirm_resource_name": "deployment/checkout-api" }   // last field required for L3
```
```json
// Error (all endpoints)
{ "error": { "code": "APPROVAL_HASH_MISMATCH", "message": "…", "details": {}, "request_id": "…" } }
```

## Error handling
| HTTP | Codes (examples) |
|------|------------------|
| 400/422 | `VALIDATION_ERROR` |
| 401/403 | `UNAUTHENTICATED`, `FORBIDDEN_ROLE` |
| 404 | `NOT_FOUND` |
| 409 | `INVALID_STATE_TRANSITION`, `APPROVAL_EXPIRED`, `APPROVAL_HASH_MISMATCH` |
| 423 | `SYSTEM_HALTED` |
| 502/503 | `LLM_UNAVAILABLE`, `HINDSIGHT_UNAVAILABLE` (degraded mode, not fatal) |

## Rules
Idempotency-Key header on POSTs · rate limits per principal · no endpoint lets a caller execute an action directly — execution is reachable **only** through the Supervisor path · agents have no public API access.

Internal (not public): Supervisor API `POST /supervisor/proposals`, `POST /supervisor/stop` over mTLS (TBD).
