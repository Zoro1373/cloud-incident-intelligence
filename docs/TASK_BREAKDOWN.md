# Task Breakdown

P0 = phase-1 must. Each task's **Definition of Done (DoD)** also requires: tests passing, lint/type check clean, docs updated, PR reviewed. IDs are used as Band work items.

| ID | Task | Feature | Depends on | Pri | Definition of Done |
|----|------|---------|-----------|-----|--------------------|
| T-001 | Repo, CI, pre-commit, secret scan [COMPLETED - Phase 0 Task 2] | — | — | P0 | CI green on empty app; foundation tests pass (5/5) |
| T-002 | Hindsight API verification spike [COMPLETED - Phase 1 Task 1] | 2 | — | P0 | Written results for all VERIFY items in HINDSIGHT_INTEGRATION_GUIDE.md |
| T-003 | PostgreSQL schema + migrations + roles [COMPLETED - Phase 2 Part 1] | all | T-001 | P0 | Matches data model; 8 ORM models, alembic configured, audit role INSERT-only |
| T-004 | Auth + RBAC (human roles) [COMPLETED - Phase 2 Part 1] | 8 | T-003 | P0 | JWT authentication, 4 roles + system, role tests pass |
| T-005 | Audit log with hash chain + verifier [COMPLETED - Phase 2 Part 1] | 7 | T-003 | P0 | SHA-256 hash chain, tamper test detects edits, deletion test detects gap, checkpoint export |
| T-006 | Incident intake API + alert webhook + dedupe [COMPLETED - Phase 2 Part 2] | 1 | T-003,T-004 | P0 | Create/list/get, confirmation gates verified retain, duplicate alerts merged |
| T-007 | Memory Service + Hindsight adapter + fake [COMPLETED - Phase 1 Task 1] | 2,4 | T-002 | P0 | Round trip on real bank; fake used in CI; 10/10 tests pass |
| T-008 | Retain gate & promotion job [COMPLETED - Phase 1 Task 1] | 2,11 | T-007,T-005 | P0 | Unverified incident cannot reach `iir-verified`; SHA-256 dedupe |
| T-009 | Recall with verification labels; Reflect wrapper [COMPLETED - Phase 1 Task 1] | 2,4 | T-007 | P0 | Labels always present in results (VERIFIED vs UNVERIFIED) |
| T-010 | Knowledge classification (Known/Related/Unknown) [COMPLETED - Phase 1 Task 1] | 3 | T-009 | P0 | Multi-signal classifier verified (Known, Related, Unknown) |
| T-011 | LLM adapter (configurable) + prompt-injection-safe templates [COMPLETED - Phase 2 Part 2] | 1 | T-001 | P0 | Provider swap by env only, prompt injection delimiters, breakout defense |
| T-012 | Tool Gateway + read-only tool framework + redaction [COMPLETED - Phase 2 Part 2] | 8 | T-004 | P0 | Strict 10-specialist allow-list, ORCH forbidden, shell injection blocked, secrets redacted |
| T-013 | Orchestrator graph (classify, delegate, merge, conflicts) [COMPLETED - Phase 2 Part 2] | 1,5 | T-006,T-010,T-011 | P0 | LangGraph 5-node workflow, parallel specialist fanout, fault isolation, assessment synthesis |
| T-014 | Agents A04, A05, A03, A09 (demo-critical) [COMPLETED - Phase 3 Parts 1 & 2] | 1 | T-012,T-013 | P0 | Golden fixtures pass; all 10 specialists (A01-A10) + 43 tools verified |
| T-015 | Agents A01, A02, A06, A07, A08, A10 [COMPLETED - Phase 3 Parts 1 & 2] | 1 | T-012,T-013 | P0 | Golden fixtures pass; concrete classes for A01-A10 registered, 49/49 tests pass |
| T-016 | Simulator: kind cluster + fault scripts [COMPLETED - Phase 7] | 15 | T-001 | P0 | ≥ 6 reproducible faults |
| T-017 | Supervisor service + policy table + validation [COMPLETED - Phase 4] | 7,8 | T-003,T-005 | P0 | Deny/approve unit tests; unknown tool = L3 |
| T-018 | Approval workflow API + UI queue [COMPLETED - Phase 4] | 6 | T-017,T-004 | P0 | Hash-bound, expiring approvals |
| T-019 | Action tickets + Executor (K8s first) [COMPLETED - Phase 4] | 7 | T-017 | P0 | Only signed tickets run |
| T-020 | Recovery manager: state export + rollout undo [COMPLETED - Phase 4] | 9 | T-019,T-016 | P0 | Simulated rollback verified |
| T-021 | Recovery verification engine [COMPLETED - Phase 4] | 11 | T-019 | P0 | `RESOLVED` impossible without pass |
| T-022 | Emergency stop (per-incident/global) [COMPLETED - Phase 4] | 6 | T-017,T-019 | P0 | Halts running simulated action |
| T-023 | Post-mortem generator [COMPLETED - Phase 5] | 10 | T-021 | P1 | Draft with timeline & status |
| T-024 | Frontend: incidents, timeline, memory panel, approvals [COMPLETED - Phase 6] | 6 | T-018 | P0 | Demo flows work |
| T-025 | Security test suite (8 cases) [COMPLETED - Phase 8] | 7,8 | T-017..T-022 | P0 | All pass in CI |
| T-026 | Demo scripts + data seed [COMPLETED - Phase 8] | — | T-014,T-021,T-024 | P0 | Six demos reproducible |
| T-027 | Snapshots for disk/DB (cloud-specific) | 9 | T-020 | P1 | Provider chosen first (TBD) |
| T-028 | Analytics views + Grafana dashboard [COMPLETED - Phase 6] | 17 | T-021 | P1 | Dashboards load |
| T-029 | Runbook generation, predictive, change impact, replay, agent monitoring [COMPLETED - Phase 7] | 12–16 | T-026 | P2 | Per [FEATURES.md](FEATURES.md) |

Critical path: T-002 → T-007 → T-009/T-010 → T-013 → T-014 → T-017 → T-019 → T-020/T-021 → T-026.
