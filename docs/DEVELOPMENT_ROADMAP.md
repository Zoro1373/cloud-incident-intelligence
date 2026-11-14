# Development Roadmap

Phase numbering note: the master prompt reserves "Phase 2 development" for after documentation review; the **blueprint** phases (1–5) are done by this document set. Development phases below are named **D0–D6** to avoid confusion.

```mermaid
gantt
  dateFormat  X
  axisFormat  %s
  section Foundation
  D0 Review & decisions     :d0, 0, 1
  D1 Skeleton & data        :d1, after d0, 2
  section Core
  D2 Memory service         :d2, after d1, 2
  D3 Agents & orchestration :d3, after d2, 3
  D4 Safety & execution     :d4, after d2, 3
  section Product
  D5 UI & demo hardening    :d5, after d3, 2
  D6 Advanced (optional)    :d6, after d5, 3
```
(Durations are relative; calendar estimates **TBD** with team size and deadline.)

| Phase | Deliverables | Depends on | Completion criteria |
|-------|--------------|-----------|---------------------|
| D0 Review | Owner decisions on open items; Hindsight account/bank; API verification spike | This docs set | `DECISIONS_AND_ASSUMPTIONS.md` blockers resolved |
| D1 Skeleton | Repo, CI, FastAPI app, PostgreSQL schema + migrations, auth/RBAC, audit log, simulator cluster | D0 | Incident CRUD, audit hash chain verified, CI green |
| D2 Memory | Memory Service, Hindsight adapter, banks, retain gate, recall labels, fake adapter | D1 | Real round trip passes; gate tests pass |
| D3 Agents | ORCH (LangGraph), Tool Gateway, A04/A05/A03/A09 first (cover demo), then remaining agents; knowledge classification | D2 | Path A & B run end-to-end read-only on simulator |
| D4 Safety | Supervisor service, policy table, tickets, executor, snapshots/state exports, rollback, verification, emergency stop | D1 (parallel with D3 after D2) | Security tests 1–8 pass; simulated rollback verified |
| D5 UI | Approval console, incident timeline, memory view, post-mortem, Grafana dashboard | D3, D4 | All six demos scripted and passing |
| D6 Advanced | Predictive detection, runbook generation, change impact, replay, agent monitoring | D5 | Per-feature acceptance in [FEATURES.md](FEATURES.md) |

## Milestones
M1 skeleton green · M2 memory round trip · M3 first end-to-end investigation · M4 first approved + verified remediation · M5 learning demo (incident 2 benefits from incident 1) · M6 demo-ready.

## Recommended implementation start
D0 spike → D1 → **D2 Memory Service**, because the Retain/Recall adapter and verified-bank gate shape every agent interface.
