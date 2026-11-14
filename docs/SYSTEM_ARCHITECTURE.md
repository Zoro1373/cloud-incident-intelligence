# System Architecture

## 1. Overview [RECOMMENDED]
Modular monolith backend (FastAPI) with clearly separated internal services, plus an **independently deployed Security Supervisor** (separate process, separate credentials, separate database role). Memory (Hindsight) and application records (PostgreSQL) are distinct systems with distinct jobs.

```mermaid
flowchart TB
  subgraph Sources
    MON[Prometheus / Alertmanager]
    ENG[Engineer UI]
  end
  subgraph Core["Backend (FastAPI + LangGraph)"]
    API[API Gateway]
    ORCH[Orchestrator]
    AG[Specialist Agents A01-A10]
    MEM[Memory Service]
    TOOLS[Tool Gateway - read-only diagnostics]
  end
  subgraph Safety["Independent Safety Domain"]
    SUP[Security & Recovery Supervisor]
    SNAP[Snapshot / Recovery Manager]
    EXEC[Action Executor]
  end
  PG[(PostgreSQL - system of record)]
  HS[(Hindsight - learned memory)]
  UI[React Approval & Dashboard UI]
  INF[Infrastructure: K8s / Docker / Cloud APIs]
  MON --> API
  ENG --> API
  UI <--> API
  API --> ORCH --> AG
  AG --> TOOLS --> INF
  ORCH --> MEM --> HS
  AG --> MEM
  ORCH --> PG
  ORCH -- proposed action --> SUP
  SUP --> PG
  SUP -- approval request --> UI
  SUP --> SNAP --> INF
  SUP --> EXEC --> INF
  EXEC -- verification --> ORCH
```

## 2. Component responsibilities
| Component | Responsibility | Must NOT |
|-----------|----------------|----------|
| API Gateway | AuthN/Z, input validation, incident intake, WebSocket events | Contain business logic |
| Orchestrator (ORCH) | Classify, delegate, merge, produce assessment, drive lifecycle | Execute infra changes |
| Specialist agents | Domain investigation via read-only tools; structured reports | Hold write credentials |
| Tool Gateway | Single choke point for diagnostic tools; arg validation, rate limits, redaction | Allow raw shell by default |
| Memory Service | Wraps Hindsight retain/recall/reflect; enforces what may be retained and into which bank | Store unverified claims as verified |
| Supervisor (SUP) | Validate, classify risk, require approval, snapshot, monitor, stop, roll back, audit | Be called "through" an agent; share code path with specialists |
| Action Executor | Runs only Supervisor-signed action tickets | Accept requests from agents directly |
| Snapshot/Recovery Manager | Create/verify recovery points per resource type | — |
| PostgreSQL | Incidents, reports, actions, approvals, audit, users | — |
| Hindsight | Semantic/graph/temporal recall and synthesis over past incidents | Act as source of truth for records |

## 3. Data flow (happy path)
1. Alert/engineer → `POST /incidents` → persisted in PostgreSQL (`RECEIVED`).
2. ORCH classifies; Memory Service **recalls** similar incidents (verified bank first).
3. Known/Related/Unknown decision; specialists run in parallel with recalled context.
4. Reports merged → consolidated assessment + remediation plan.
5. Each plan step → **Action Proposal** → SUP → risk level, validation, snapshot, approval.
6. Executor performs approved step; SUP monitors.
7. ORCH runs recovery verification; on success incident `RESOLVED`.
8. Post-mortem drafted; on human confirmation, verified knowledge is **retained** to Hindsight.

## 4. Deployment topology (local/dev)
Docker Compose: `api`, `supervisor`, `postgres`, `frontend`, `prometheus`, `grafana`, plus a kind/minikube cluster as the simulated target. Hindsight is external (Hindsight Cloud or self-hosted — **TBD**, see [DECISIONS_AND_ASSUMPTIONS.md](DECISIONS_AND_ASSUMPTIONS.md)).

## 5. Technology decisions
Summarised here; detail in [TECH_STACK.md](TECH_STACK.md).
| Decision | Choice | Reason |
|----------|--------|--------|
| Orchestration | LangGraph | Explicit state graph, parallel branches, human-in-the-loop interrupts |
| Supervisor isolation | Separate process + credentials | Independent checks must not share a compromise path |
| Records vs memory | PostgreSQL + Hindsight | Transactional audit vs. semantic recall |

## 6. Cross-cutting requirements
Idempotent actions · correlation ID on every event · structured logging with secret redaction · all external text treated as untrusted · configurable LLM provider.

Related: [AGENT_SPECIFICATIONS.md](AGENT_SPECIFICATIONS.md), [SECURITY_ARCHITECTURE.md](SECURITY_ARCHITECTURE.md), [HINDSIGHT_MEMORY_ARCHITECTURE.md](HINDSIGHT_MEMORY_ARCHITECTURE.md).
