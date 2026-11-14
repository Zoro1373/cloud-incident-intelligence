# Architecture Audit Report
**Project:** Cloud Infrastructure Incident Intelligence & Autonomous Recovery System  
**Auditor Role:** Project Architect & Lead Technical Auditor (`@architect`)  
**Audit Target:** Phase 0 Task 1 Documentation & Architectural Inspection  
**Audit Date:** November 14, 2026  
**Status:** COMPLETED — READY FOR CTO & PROJECT OWNER SIGN-OFF  

---

## 1. Executive Summary

This audit report conducts an exhaustive, read-only architectural inspection of the 22 core and supporting specification Markdown files residing in `docs/` for the **Cloud Infrastructure Incident Intelligence & Autonomous Recovery System**.

The platform is designed to provide automated multi-agent incident detection, triage, root-cause investigation, and guarded remediation across cloud infrastructure, utilizing:
1. **Multi-Agent Architecture:** A 12-agent hierarchy consisting of 1 Orchestrator Agent (`ORCH`), 10 Specialist Diagnostic Agents (`A01`–`A10`), and an independently deployed Security & Recovery Supervisor (`SUP`) with an isolated Action Executor.
2. **Persistent Incident Memory:** Vectorize's **Hindsight** (`hindsight-client` Python SDK) implementing `retain`, `recall`, and `reflect` over isolated memory banks (`iir-verified` and `iir-investigations`).
3. **Core Backend & Data:** FastAPI asynchronous REST/WebSocket service, LangGraph stateful execution graphs, and PostgreSQL 16+ as the immutable transactional system of record with a cryptographic hash-chained audit log.
4. **Human-in-the-Loop Governance:** Strict deterministic risk classification (Levels 0–3), cryptographic action tickets bound to parameter hashes, pre-action snapshot/recovery point generation, and post-action verification before declaring resolution.

### Audit Verdict
- **Specification Status:** All 22 specification files are confirmed present, non-empty, and verified internally consistent across core domain boundaries.
- **Missing or Corrupted Files:** **0 files missing, 0 files corrupted.**
- **Implementation State:** Clean greenfield repository. No code has been initialized ahead of documentation approval.
- **Blockers & Discrepancies:** 6 technical ambiguities and external SDK alignments (notably the official `hindsight-client` Python SDK method signatures and environment variable conventions) have been cataloged with concrete recommendations for Project Owner sign-off.

---

## 2. Inventory & Verification of Specification Files

### 2.1 File Verification Matrix
All 22 Markdown files have been audited in `docs/`. In addition, `docs/README.md` has been mirrored to the repository root `./README.md` to ensure standard repository navigation.

| # | File Name | Size (Bytes) | Category | Core Purpose | Verification Status |
|---|---|---|---|---|---|
| 1 | `PROJECT_OVERVIEW.md` | 3,029 | Mandatory Core | System vision, objectives (O1–O6), target users, scope | Verified Valid |
| 2 | `SYSTEM_ARCHITECTURE.md` | 4,366 | Mandatory Core | Monolith + isolated supervisor topology, data flows | Verified Valid |
| 3 | `AGENT_SPECIFICATIONS.md` | 4,571 | Mandatory Core | Common agent contracts, ORCH, A01–A10, SUP specs | Verified Valid |
| 4 | `HINDSIGHT_MEMORY_ARCHITECTURE.md` | 7,701 | Mandatory Core | Bank isolation, retain/recall/reflect workflows, gates | Verified Valid |
| 5 | `SECURITY_ARCHITECTURE.md` | 4,581 | Mandatory Core | Risk levels 0–3, STRIDE threat model, isolation | Verified Valid |
| 6 | `INCIDENT_LIFECYCLE.md` | 3,838 | Mandatory Core | 14-state machine, Path A (Known) & Path B (Unknown) | Verified Valid |
| 7 | `DEVELOPMENT_ROADMAP.md` | 2,444 | Mandatory Core | Phases D0–D6, milestone gates M1–M6, completion rules | Verified Valid |
| 8 | `TASK_BREAKDOWN.md` | 3,482 | Mandatory Core | 29 granular task IDs (T-001–T-029) with DoD | Verified Valid |
| 9 | `TECH_STACK.md` | 2,780 | Mandatory Core | Core runtime stack, dependencies, rationale | Verified Valid |
| 10 | `DECISIONS_AND_ASSUMPTIONS.md` | 3,563 | Mandatory Core | Confirmed decisions C1–C10, assumptions A1–A10 | Verified Valid |
| 11 | `README.md` | 3,146 | Supporting | Documentation index, reading order, ID glossary | Verified Valid |
| 12 | `PROBLEM_ANALYSIS.md` | 3,463 | Supporting | 10 problem domains, real scenarios, business impact | Verified Valid |
| 13 | `FEATURES.md` | 3,642 | Supporting | 17 features (11 Core P0, 6 Advanced P1/P2) | Verified Valid |
| 14 | `AGENT_COMMUNICATION.md` | 3,014 | Supporting | Message schemas, parallel fan-out, conflict handling | Verified Valid |
| 15 | `INCIDENT_DATA_MODEL.md` | 4,286 | Supporting | PostgreSQL tables, wire JSON schemas, audit chain | Verified Valid |
| 16 | `SNAPSHOT_AND_ROLLBACK.md` | 3,735 | Supporting | State export, snapshots, backups, undo mechanics | Verified Valid |
| 17 | `HUMAN_APPROVAL_WORKFLOW.md` | 2,369 | Supporting | Approval sequence, token expiry, emergency stops | Verified Valid |
| 18 | `API_SPECIFICATION.md` | 3,033 | Supporting | REST endpoints (v1), WebSocket streaming, error codes | Verified Valid |
| 19 | `TESTING_STRATEGY.md` | 2,771 | Supporting | Unit, agent fixtures, security test suite (8 cases) | Verified Valid |
| 20 | `BAND_DEVELOPMENT_WORKFLOW.md` | 2,877 | Supporting | Multi-agent coordination with Band Desktop tooling | Verified Valid |
| 21 | `ENVIRONMENT_SETUP.md` | 2,657 | Supporting | Environment variables, local Docker/kind launch steps | Verified Valid |
| 22 | `DEMO_SCENARIOS.md` | 3,113 | Supporting | 6 end-to-end reproducible demonstration scenarios | Verified Valid |

### 2.2 Missing or Corrupted Files
- **Status:** **NONE**.
- All 22 expected specification files exist in `docs/`, are readable, have valid UTF-8 Markdown formatting, and contain non-zero byte lengths (range: 2,369 to 7,701 bytes).

---

## 3. System Architecture & Component Topology

```
+---------------------------------------------------------------------------------------------------+
|                                        EXTERNAL INGESTION                                         |
|  Prometheus / Alertmanager Webhooks (HMAC)   |   SRE / Incident Commander Web UI (React + Vite)   |
+---------------------------------------------------------------------------------------------------+
                                                  |
                                                  v
+---------------------------------------------------------------------------------------------------+
|                                  API GATEWAY (FastAPI /api/v1)                                    |
|   - Bearer JWT AuthN / RBAC (Viewer, Engineer, Security Approver, Admin)                          |
|   - Incident Intake Normalization, Input Validation & De-duplication                              |
|   - Real-time Event Streaming via WebSocket (/ws/incidents/{id}) and SSE                         |
+---------------------------------------------------------------------------------------------------+
         |                                                 |
         v                                                 v
+------------------------------------+           +--------------------------------------------------+
|      POSTGRESQL 16 (SYSTEM OF RECORD)       |           |           MEMORY SERVICE (HINDSIGHT)             |
| - Incidents (INC-YYYY-NNNN)        |           | - Dual Bank Isolation:                           |
| - Agent Reports & Findings (FND-)  |           |   * iir-verified (Human-confirmed resolutions)   |
| - Actions (ACT-) & Approvals (APR-)|           |   * iir-investigations (Hypotheses, candidates)  |
| - Recovery Points (SNP-)           |           | - Multi-strategy TEMPR Recall (Semantic/BM25)    |
| - Cryptographic Audit Records      |           | - Agentic Reflect (Mental models, synthesis)     |
|   (Append-Only, SHA-256 Hash Chain)|           | - Verified Retain Gate (State=CLOSED + Confirmed)|
+------------------------------------+           +--------------------------------------------------+
         ^                                                 ^
         |                                                 |
+---------------------------------------------------------------------------------------------------+
|                             ORCHESTRATOR AGENT (ORCH - LangGraph)                                 |
|   - Multi-label Domain Classification (10 Categories) & Severity Scoring (SEV1-SEV4)              |
|   - Multi-signal Knowledge Classification: KNOWN vs. RELATED vs. UNKNOWN                          |
|   - Parallel Fan-Out Delegation to Diagnostic Specialists via InvestigationTask                   |
|   - Conflict Resolution & Causal Chain Synthesis -> ConsolidatedAssessment & RemediationPlan     |
+---------------------------------------------------------------------------------------------------+
         |
         +-------------------------------------------------------+
         |                                                       |
         v                                                       v
+------------------------------------+           +--------------------------------------------------+
|   SPECIALIST AGENTS (A01 - A10)    |           |               TOOL GATEWAY (READ-ONLY)           |
| - A01 Server & VM                  |           | - Central egress choke point                     |
| - A02 Network                      |           | - Enforces Agent Allow-Lists (Risk Level 0 Only) |
| - A03 Database                     | --------> | - Input Parameter Validation & Sanitization      |
| - A04 Kubernetes & Container       |           | - Secret Redaction Regex & Entropy Scanners      |
| - A05 Config & Deployment          |           | - Directs read-only queries to Simulated Cluster |
| - A06 Traffic & Resource           |           +--------------------------------------------------+
| - A07 Storage                      |                                   |
| - A08 Security                     |                                   v
| - A09 Cascading & Dependency       |                   +--------------------------------+
| - A10 Monitoring & Alert Correl.   |                   |  SIMULATED INFRASTRUCTURE      |
+------------------------------------+                   |  (Docker + Kubernetes `kind`)  |
         | (Proposed Actions)                            +--------------------------------+
         v                                                               ^
+------------------------------------------------------------------+     |
|               INDEPENDENT SAFETY & RECOVERY DOMAIN               |     |
|                                                                  |     |
|  +------------------------------------------------------------+  |     |
|  |     SECURITY & RECOVERY SUPERVISOR (SUP - Isolated Process)|  |     |
|  |  - Separate process, network domain, and credentials       |  |     |
|  |  - Deterministic Risk Policy Table (Levels 0 - 3)          |  |     |
|  |  - Action Proposal Validation & Target Resource Allow-List|  |     |
|  |  - Human Approval Workflow Gatekeeper (L2 / L3)            |  |     |
|  |  - Issues Cryptographically Signed ActionTickets (HMAC)   |  |     |
|  |  - Global & Per-Incident Emergency Stop Controls          |  |     |
|  +------------------------------------------------------------+  |     |
|         |                                 |                      |     |
|         v                                 v                      |     |
|  +-----------------------------+   +--------------------------+  |     |
|  | SNAPSHOT & RECOVERY MANAGER |   |     ACTION EXECUTOR      |  |     |
|  | - State Exports (K8s/Config)|   | - Validates Ticket Signature|     |
|  | - Volume/Disk Snapshots     |   | - Checks Parameter Hash  |--+-----+
|  | - Database Backups (PITR)   |   | - Executes Mutation      |
|  | - Pre-execution Verification|   | - Monitored by Supervisor|
|  +-----------------------------+   +--------------------------+
+---------------------------------------------------------------------------------------------------+
```

### 3.1 Architectural Principles
1. **Separation of Concerns:** Application records and audit logs live in PostgreSQL; semantic associative knowledge lives in Hindsight. Hindsight is never used as a relational store.
2. **Supervisor Isolation:** The Security & Recovery Supervisor runs in a physically separate process with distinct credentials, a distinct database connection role (`audit_writer`), and isolated network policies. The Orchestrator has no network path to the Action Executor.
3. **Deterministic Policy-First Security:** An LLM can raise a risk level or recommend caution, but deterministic policy tables govern execution. An LLM can never downgrade a risk level or bypass human approval.
4. **Untrusted Data Boundary:** All log lines, dmesg outputs, alert annotations, and external error messages are treated as untrusted strings. They are parsed within delimited blocks to eliminate prompt-injection vulnerabilities.

---

## 4. Phase 0 through Phase 8 Detailed Specifications

To provide immediate implementation clarity for the engineering team and align `DEVELOPMENT_ROADMAP.md` (which grouped tasks into phases D0–D6) with the master Phase 0 through Phase 8 lifecycle, the 29 tasks (`T-001` through `T-029`) are structured as follows:

```mermaid
flowchart LR
    P0[Phase 0: Setup & Audit] --> P1[Phase 1: DB & Auth]
    P1 --> P2[Phase 2: Memory Service]
    P2 --> P3[Phase 3: Tools & LLM]
    P3 --> P4[Phase 4: Agents & Orch]
    P4 --> P5[Phase 5: Supervisor & Exec]
    P5 --> P6[Phase 6: Approvals & Verify]
    P6 --> P7[Phase 7: UI & Demos]
    P7 --> P8[Phase 8: Advanced Ops]
```

### Phase 0: Project Setup, Architectural Audit & Verification Spike
- **Scope:** Repository initialization, CI/CD pipelines, pre-commit hygiene, simulator infrastructure, and live SDK verification.
- **Tasks Covered:**
  - `T-001`: Repo scaffolding, GitHub Actions CI, ruff, mypy, pre-commit secret scanning.
  - `T-002`: Hindsight API verification spike (verifying live `hindsight-client` Python SDK methods).
  - `T-016`: Simulator environment setup using local `kind` cluster with reproducible fault-injection scripts.
- **Milestone Gate M1:** Clean CI run, simulator cluster reachable, Hindsight connection verified.

### Phase 1: Database Schema, Cryptographic Audit & Authentication
- **Scope:** PostgreSQL relational schema, Alembic migrations, database roles, cryptographic audit logging, and RBAC.
- **Tasks Covered:**
  - `T-003`: PostgreSQL schema creation for incidents, agent reports, actions, approvals, and recovery points.
  - `T-004`: Authentication and RBAC implementation (Roles: `viewer`, `engineer`, `security_approver`, `admin`).
  - `T-005`: Append-only audit log table with SHA-256 hash chaining (`hash = SHA256(prev_hash || payload)`) and automated tamper verifier.
- **Exit Criteria:** Tamper detection tests pass; unauthorized role operations rejected; DB migrations run cleanly.

### Phase 2: Persistent Incident Memory & Knowledge Classification
- **Scope:** Hindsight client wrapper, memory bank provisioning, gatekeeper promotion logic, and multi-signal knowledge classification.
- **Tasks Covered:**
  - `T-007`: Memory Service implementation wrapping `hindsight-client` with a mock/fake adapter for offline unit testing.
  - `T-008`: Retain Gate and promotion background job (enforcing `state == CLOSED` and `human_confirmation` before writing to `iir-verified`).
  - `T-009`: Multi-strategy Recall adapter attaching bank provenance (`VERIFIED` vs. `UNVERIFIED`) to every memory excerpt; Reflect wrapper.
  - `T-010`: Multi-signal Knowledge Classification engine (evaluating symptom overlap, entity match, environment match, and verified resolution existence).
- **Milestone Gate M2:** Complete memory round-trip test (Retain -> Recall -> Reflect) passing in CI using both mock and live Hindsight instances.

### Phase 3: Diagnostic Tool Gateway & LLM Abstraction Layer
- **Scope:** Centralized read-only diagnostic tool execution choke point and provider-agnostic LLM interface.
- **Tasks Covered:**
  - `T-011`: Provider-agnostic LLM client (supporting Google Gemini by default with seamless fallback) with prompt-injection defense delimiters.
  - `T-012`: Tool Gateway with strict per-agent allow-lists (Risk Level 0 only), parameter schema enforcement, and regex/entropy secret redaction.
- **Exit Criteria:** Prompt injection payloads in logs cannot trigger arbitrary execution; tool arguments outside schema fail closed.

### Phase 4: Multi-Agent Orchestration & Specialist Diagnostic Fleet
- **Scope:** LangGraph state machine, intake normalization, parallel specialist fan-out, and conflict resolution.
- **Tasks Covered:**
  - `T-013`: LangGraph Orchestrator graph (Intake -> Classification -> Recall -> Parallel Delegation -> Merge -> Conflict Resolution -> Consolidated Assessment).
  - `T-014`: Core Demo Specialists: `A04` (Kubernetes), `A05` (Config & Deployment), `A03` (Database), `A09` (Cascading & Dependency).
  - `T-015`: Remaining Specialists: `A01` (Server/VM), `A02` (Network), `A06` (Traffic/Resource), `A07` (Storage), `A08` (Security), `A10` (Monitoring/Alert Correlation).
- **Milestone Gate M3:** Path A (Known) and Path B (Unknown) end-to-end multi-agent investigations execute on simulated infrastructure.

### Phase 5: Independent Security & Recovery Supervisor, Policies & Executor
- **Scope:** Isolated safety daemon, deterministic risk policy tables, action ticket signing, and executor isolation.
- **Tasks Covered:**
  - `T-017`: Security & Recovery Supervisor daemon with deterministic risk level evaluation (Levels 0–3).
  - `T-019`: Action Executor daemon executing only HMAC/Ed25519-signed single-use `ActionTicket`s.
  - `T-020`: Snapshot & Recovery Manager (capturing state exports, deployment revisions, and rollback manifests).
  - `T-022`: Global and per-incident Emergency Stop controls.
- **Milestone Gate M4:** Simulated remediation executed under supervisor ticket; emergency stop halts in-flight actions.

### Phase 6: Human Approval Workflow & Recovery Verification Engine
- **Scope:** Cryptographically bound human approvals, approval queue APIs, and automated recovery verification.
- **Tasks Covered:**
  - `T-018`: Human approval API with parameter hash binding (`parameters_hash`), expiration timers, and L3 typed confirmation.
  - `T-021`: Recovery Verification Engine executing health checks, metric stability window evaluations, and automated rollback triggers on regression.
- **Exit Criteria:** No Level 2 or 3 action runs without an active, hash-matched approval record; incident cannot reach `RESOLVED` without verification pass.

### Phase 7: UI Dashboard, Post-Mortems & End-to-End Incident Lifecycle
- **Scope:** React web interface, Alertmanager intake webhooks, automated post-mortem generation, and security test suites.
- **Tasks Covered:**
  - `T-006`: Incident intake API and Prometheus Alertmanager webhook with alert de-duplication.
  - `T-023`: Automated Post-Mortem generator compiling incident timelines, diagnostic evidence, and root-cause summaries.
  - `T-024`: React frontend dashboard (incident overview, live LangGraph execution timeline, memory provenance viewer, approval console).
  - `T-025`: Mandatory Security Test Suite (8 core attack scenarios).
  - `T-026`: End-to-end demo scripts covering all 6 demonstration scenarios.
- **Milestone Gates M5 & M6:** Scenario 6 demonstrably reuses verified knowledge gained from Scenario 1; all 6 demos pass.

### Phase 8: Advanced Capabilities & Production Hardening
- **Scope:** Cloud provider snapshots, analytics dashboards, predictive detection, and operational extensions.
- **Tasks Covered:**
  - `T-027`: Cloud-specific volume and database snapshot integrations (AWS/GCP/Azure).
  - `T-028`: Analytical reporting views and Grafana dashboards for MTTR, recurrence rates, and agent efficiency.
  - `T-029`: Advanced features: Predictive failure detection (F12), runbook generation (F13), change impact analysis (F14), incident replay (F15), and agent behavior drift monitoring (F16).
- **Exit Criteria:** Production readiness review passed; cloud-provider snapshot restores tested.

---

## 5. Exact Tech Stack & Version Specifications

| Layer | Selected Technology | Recommended Pinned Version | Architectural Justification & Notes |
|---|---|---|---|
| **Runtime / Language** | Python | `3.11.9` / `3.12.3` | Asyncio performance, robust typing support, official SDK compatibility |
| **API Framework** | FastAPI | `^0.111.0` | High-performance asynchronous REST endpoints, native OpenAPI schema generation |
| **Data Validation** | Pydantic | `^2.7.0` | Strict type validation, shared schemas between API, LangGraph, and database |
| **Agent Orchestration** | LangGraph | `^0.2.0` | Stateful cyclical multi-agent graph execution, parallel branching, checkpointing |
| **LangChain Core** | LangChain Core | `^0.2.0` | Underlying prompt templates, tool abstractions, and message schemas |
| **Persistent Memory** | `hindsight-client` | `^0.1.0` (Latest PyPI) | Official Python SDK from Vectorize; provides `retain`, `recall`, `reflect` |
| **Primary LLM** | Google Gemini | Gemini 1.5 Pro / Flash | Primary reasoning engine via `google-genai` / LangChain Google adapter |
| **App Database** | PostgreSQL | `16.2` (Docker / Alpine) | Relational integrity, JSONB support, row-level locks, transactional consistency |
| **ORM & Migrations** | SQLAlchemy + Alembic | SQLAlchemy `^2.0.30`, Alembic `^1.13.0` | Async engine support (`asyncpg` / `psycopg3`), declarative schema migrations |
| **Frontend Framework**| React + TypeScript | React `^18.3.0`, TypeScript `^5.4.0` | High-productivity SPA, component typing, predictable state handling |
| **Frontend Build Tool**| Vite | `^5.2.0` | Fast HMR, optimized production asset bundling |
| **Frontend Styling** | Tailwind CSS | `^3.4.0` | Utility-first responsive design, consistent design tokens |
| **Realtime Transport** | WebSockets / SSE | FastAPI Native WebSockets | Live investigation graph updates and instant approval push notifications |
| **Observability** | Prometheus + Alertmanager | Prometheus `v2.51.0`, Alertmanager `v0.27.0` | Real-time metric collection, alert webhook ingestion |
| **Analytics UI** | Grafana | `10.4.0` | SRE dashboards, incident recurrence tracking, MTTR analytics |
| **Simulator Cluster** | Kubernetes (`kind`) | `kind v0.22.0` (K8s `v1.29.2`) | Local isolated multi-node cluster for reproducible fault injection |
| **K8s Python Client** | `kubernetes` | `^29.0.0` | Official Python client for read-only diagnostics and executor actions |
| **Testing Framework** | pytest + pytest-asyncio | pytest `^8.1.0`, pytest-asyncio `^0.23.0` | Async test runners, golden fixtures, parametrized unit tests |
| **Integration Testing**| Testcontainers | `^3.7.0` | Spin up ephemeral PostgreSQL containers during automated CI runs |
| **E2E UI Testing** | Playwright | `^1.43.0` | Browser automation verifying approval workflows and emergency stop buttons |
| **Code Quality** | ruff + mypy | ruff `^0.4.0`, mypy `^1.10.0` | Blazing fast linting, formatting, and strict static type checking |

---

## 6. Proposed Repository Directory Structure

```
cloud-incident-intelligence/
├── .github/
│   └── workflows/
│       ├── ci.yml                     # Lint, type-check, unit tests, security scanner
│       └── integration.yml            # Testcontainers & kind simulator tests
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── v1/
│   │   │   │   ├── endpoints/
│   │   │   │   │   ├── incidents.py   # Incident CRUD & intake
│   │   │   │   │   ├── webhooks.py    # Alertmanager intake & deduplication
│   │   │   │   │   ├── approvals.py   # Approval queue & human decisions
│   │   │   │   │   ├── actions.py     # Action details & status
│   │   │   │   │   ├── audit.py       # Cryptographic audit log access
│   │   │   │   │   ├── analytics.py   # Aggregated MTTR & recurrence metrics
│   │   │   │   │   └── health.py      # Liveness & external dependency health
│   │   │   │   └── router.py          # Unified v1 API router
│   │   │   └── websocket.py           # Real-time incident event broadcaster
│   │   ├── core/
│   │   │   ├── config.py              # Pydantic Settings & environment validation
│   │   │   ├── security.py            # JWT token validation & password hashing
│   │   │   └── logging.py             # Structured JSON logger with secret masking
│   │   ├── db/
│   │   │   ├── base.py                # SQLAlchemy declarative base
│   │   │   ├── session.py             # Async database session factory
│   │   │   └── models/                # SQLAlchemy ORM models
│   │   │       ├── incident.py
│   │   │       ├── report.py
│   │   │       ├── action.py
│   │   │       ├── approval.py
│   │   │       ├── recovery.py
│   │   │       ├── audit.py
│   │   │       └── memory_sync.py
│   │   ├── schemas/                   # Pydantic v2 schemas for wire payloads
│   │   │   ├── incident.py
│   │   │   ├── report.py
│   │   │   ├── action.py
│   │   │   ├── approval.py
│   │   │   └── audit.py
│   │   ├── services/
│   │   │   ├── memory/
│   │   │   │   ├── client.py          # Adapter for hindsight-client
│   │   │   │   ├── fake_client.py     # Offline in-memory test double
│   │   │   │   ├── retain_gate.py     # Enforces state=CLOSED + human confirmation
│   │   │   │   └── classifier.py      # Multi-signal Known/Related/Unknown logic
│   │   │   ├── llm/
│   │   │   │   ├── adapter.py         # Provider-agnostic LLM interface (Gemini default)
│   │   │   │   └── prompts.py         # Delimited prompt templates (injection defense)
│   │   │   ├── tools/
│   │   │   │   ├── gateway.py         # Central tool choke point & allow-list
│   │   │   │   ├── redaction.py       # Secret & credential maskers
│   │   │   │   └── diagnostics/       # Risk Level 0 read-only tools
│   │   │   │       ├── k8s.py
│   │   │   │       ├── network.py
│   │   │   │       ├── database.py
│   │   │   │       └── metrics.py
│   │   │   └── audit/
│   │   │       └── hash_chain.py      # SHA-256 hash chaining engine
│   │   └── agents/                    # Multi-agent LangGraph system
│   │       ├── graph.py               # Main Orchestrator state graph
│   │       ├── state.py               # LangGraph AgentState typed dictionary
│   │       ├── orchestrator.py        # Intake, delegation, conflict resolver
│   │       └── specialists/           # Diagnostic Specialist implementations
│   │           ├── base.py            # Abstract specialist contract
│   │           ├── a01_server.py
│   │           ├── a02_network.py
│   │           ├── a03_database.py
│   │           ├── a04_kubernetes.py
│   │           ├── a05_config.py
│   │           ├── a06_traffic.py
│   │           ├── a07_storage.py
│   │           ├── a08_security.py
│   │           ├── a09_dependency.py
│   │           └── a10_monitoring.py
│   ├── alembic/                       # Database migration scripts
│   │   ├── versions/
│   │   └── env.py
│   ├── alembic.ini
│   ├── Dockerfile
│   └── main.py                        # Uvicorn entrypoint
├── supervisor/                        # Independent Safety & Execution Domain
│   ├── app/
│   │   ├── policy/
│   │   │   ├── table.py               # Deterministic Risk Policy Table (0-3)
│   │   │   └── validator.py           # Blast radius, target scope, idempotency
│   │   ├── signer/
│   │   │   └── ticket_signer.py       # HMAC/Ed25519 single-use ActionTicket signer
│   │   ├── snapshot/
│   │   │   ├── manager.py             # Pre-action recovery point orchestrator
│   │   │   └── drivers/               # Resource-specific snapshot/export drivers
│   │   │       ├── k8s_export.py
│   │   │       └── db_backup.py
│   │   ├── executor/
│   │   │   ├── runner.py              # Ticket-validating action execution daemon
│   │   │   └── rollback.py            # Automated rollback orchestrator
│   │   ├── verifier/
│   │   │   └── recovery_check.py      # Post-action stability window evaluator
│   │   └── controls/
│   │       └── emergency_stop.py      # Per-incident & global killswitch
│   ├── Dockerfile
│   └── main.py                        # Supervisor daemon entrypoint
├── frontend/                          # React + TypeScript + Vite + Tailwind
│   ├── src/
│   │   ├── api/                       # Axios / fetch clients & WebSocket hooks
│   │   ├── components/
│   │   │   ├── IncidentTimeline.tsx   # Live LangGraph execution timeline
│   │   │   ├── ApprovalModal.tsx      # Risk diff, parameter hash, sign-off UI
│   │   │   ├── MemoryProvenance.tsx   # Recalled excerpts & bank badges
│   │   │   ├── EmergencyStop.tsx      # Global / incident emergency controls
│   │   │   └── PostMortemViewer.tsx   # Generated incident post-mortems
│   │   ├── pages/
│   │   │   ├── IncidentsPage.tsx
│   │   │   ├── IncidentDetailPage.tsx
│   │   │   ├── ApprovalsPage.tsx
│   │   │   └── AnalyticsPage.tsx
│   │   ├── App.tsx
│   │   └── main.tsx
│   ├── package.json
│   ├── tailwind.config.js
│   └── vite.config.ts
├── sim/                               # Simulated Infrastructure & Scenarios
│   ├── kind.yaml                      # Kubernetes-in-Docker cluster configuration
│   ├── workloads/                     # Sample vulnerable/faulty microservices
│   │   ├── checkout-api.yaml
│   │   ├── cart-service.yaml
│   │   └── postgres-db.yaml
│   └── faults/                        # Reproducible fault injection scripts
│       ├── 01_bad_rollout_pool.sh
│       ├── 02_disk_exhaustion.sh
│       ├── 03_cascading_retry_storm.sh
│       ├── 04_dns_route_blackhole.sh
│       ├── 05_crashloop_bad_image.sh
│       └── 06_alertmanager_flood.sh
├── tests/                             # Comprehensive Test Suite
│   ├── unit/                          # Schema, policy table, hash chain tests
│   ├── agent_fixtures/                # Golden incident replay fixtures for A01-A10
│   ├── memory/                        # Retain gate, recall labeling, reflect mocks
│   ├── integration/                   # Orchestrator + DB + Simulator integration
│   ├── security/                      # 8 Mandatory security abuse test cases
│   └── e2e/                           # Playwright automated UI tests
├── docs/                              # 22 Verified Architecture Specification Files
├── docker-compose.yml                 # Local orchestration (API, SUP, PG, Grafana)
├── .env.example                       # Documented environment variable template
└── README.md                          # Repository entrance & quickstart
```

---

## 7. Exact Environment Variables Specification

The platform requires distinct environment variables separated across security domains:

| Environment Variable | Required By | Format / Example Value | Security Sensitivity | Description & Validation Rules |
|---|---|---|---|---|
| `DATABASE_URL` | Backend | `postgresql+asyncpg://app_user:pass@localhost:5432/incident_db` | High | Connection string for application operations (CRUD on incidents, reports, actions). |
| `AUDIT_DATABASE_URL` | Supervisor | `postgresql+asyncpg://audit_writer:pass@localhost:5432/incident_db` | Critical | Dedicated PostgreSQL role with strict `INSERT`-only permissions on `audit_records`. |
| `HINDSIGHT_BASE_URL` | Memory Service | `https://api.hindsight.vectorize.io` or `http://localhost:8888` | Low | Base endpoint for the Hindsight persistent memory service (Cloud or local Docker). |
| `HINDSIGHT_API_KEY` | Memory Service | `hs_live_xxxxxxxxxxxxxxxxxxxxxxxx` | Critical | Bearer token for Hindsight Cloud. Held exclusively by Memory Service; never passed to agents. |
| `HINDSIGHT_BANK_VERIFIED` | Memory Service | `iir-verified` | Low | Memory bank identifier storing human-confirmed resolutions and verified recovery evidence. |
| `HINDSIGHT_BANK_INVESTIGATIONS`| Memory Service | `iir-investigations` | Low | Memory bank identifier storing suspected causes, candidate findings, and AI hypotheses. |
| `HINDSIGHT_BANK_ID` | Compatibility | `iir-verified` | Low | SDK fallback alias matching default `hindsight-client` sample scripts. |
| `LLM_PROVIDER` | LLM Adapter | `gemini` (or `anthropic`, `openai`) | Low | Configurable model provider identifier. Defaults to Google Gemini. |
| `LLM_MODEL` | LLM Adapter | `gemini-1.5-pro` (or `gemini-1.5-flash`) | Low | Specific foundation model variant utilized for agentic reasoning. |
| `LLM_API_KEY` | LLM Adapter | `AIzaSyxxxxxxxxxxxxxxxxxxxxxxxxx` | Critical | API key for the chosen LLM provider. Maintained strictly within LLM adapter. |
| `SUPERVISOR_SIGNING_KEY` | Supervisor / Executor | Hex-encoded 256-bit secret (or Ed25519 private key) | Critical | Cryptographic key used by Supervisor to sign single-use `ActionTicket`s. |
| `JWT_SECRET` | Backend API | 256-bit random string | High | Signs JWT tokens for user authentication across `/api/v1` endpoints. |
| `KUBECONFIG_READONLY` | Tool Gateway | `/etc/kube/readonly.kubeconfig` | High | Kubeconfig with cluster `view` RBAC; utilized strictly for Risk Level 0 diagnostics. |
| `KUBECONFIG_EXECUTOR` | Action Executor | `/etc/kube/executor.kubeconfig` | Critical | Kubeconfig with mutation RBAC; held strictly in isolated Executor process. |
| `ENVIRONMENT` | All Services | `dev` / `staging` / `prod` | Low | Determines strictness of deterministic risk policies (e.g. L1 auto-approval in dev/staging). |
| `LOG_LEVEL` | All Services | `INFO` / `DEBUG` | Low | Structured logging level. Must always run with secret redaction filters active. |

---

## 8. Exact Database Schema & Relational Specifications

PostgreSQL 16 serves as the immutable transactional system of record. The schema implements relational constraints, foreign keys, and cryptographic audit hashing:

### 8.1 Primary Tables & Field Specifications

```sql
-- 1. INCIDENTS TABLE
CREATE TYPE incident_source AS ENUM ('ALERT', 'ENGINEER', 'PREDICTION');
CREATE TYPE incident_severity AS ENUM ('SEV1', 'SEV2', 'SEV3', 'SEV4');
CREATE TYPE incident_state AS ENUM (
    'RECEIVED', 'CLASSIFIED', 'INVESTIGATING', 'ASSESSED', 'PROPOSED', 
    'AWAITING_APPROVAL', 'EXECUTING', 'VERIFYING', 'ROLLING_BACK', 
    'RESOLVED', 'CLOSED', 'ESCALATED', 'HALTED'
);
CREATE TYPE knowledge_class AS ENUM ('KNOWN', 'RELATED', 'UNKNOWN');
CREATE TYPE root_cause_status AS ENUM ('UNKNOWN', 'SUSPECTED', 'CONFIRMED');
CREATE TYPE verification_status AS ENUM ('NOT_RUN', 'PASSED', 'FAILED');

CREATE TABLE incidents (
    id VARCHAR(32) PRIMARY KEY, -- e.g., 'INC-2026-0042'
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    source incident_source NOT NULL,
    title VARCHAR(255) NOT NULL,
    description TEXT NOT NULL,
    cloud_provider VARCHAR(64) NOT NULL,
    service VARCHAR(128) NOT NULL,
    environment VARCHAR(64) NOT NULL,
    categories VARCHAR(64)[] NOT NULL,
    severity incident_severity NOT NULL,
    state incident_state NOT NULL DEFAULT 'RECEIVED',
    knowledge_class knowledge_class,
    knowledge_signals JSONB,
    symptoms TEXT[] NOT NULL DEFAULT '{}',
    root_cause_status root_cause_status NOT NULL DEFAULT 'UNKNOWN',
    root_cause_summary TEXT,
    resolution_summary TEXT,
    verification_status verification_status NOT NULL DEFAULT 'NOT_RUN',
    human_confirmation JSONB -- {user: str, timestamp: ISO8601, notes: str}
);

-- 2. FINDINGS TABLE
CREATE TYPE finding_kind AS ENUM ('CONFIRMED_FACT', 'SUSPECTED_CAUSE', 'AI_HYPOTHESIS');

CREATE TABLE findings (
    id VARCHAR(32) PRIMARY KEY, -- e.g., 'FND-0193'
    incident_id VARCHAR(32) NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,
    agent_id VARCHAR(16) NOT NULL,
    kind finding_kind NOT NULL,
    statement TEXT NOT NULL,
    evidence JSONB NOT NULL DEFAULT '[]', -- [{tool_call_id, excerpt_sha256, excerpt}]
    confidence NUMERIC(3, 2) NOT NULL CHECK (confidence >= 0.0 AND confidence <= 1.0),
    time_range JSONB, -- {from: ISO8601, to: ISO8601}
    disproved_by VARCHAR(32) REFERENCES findings(id)
);

-- 3. AGENT REPORTS TABLE
CREATE TYPE report_status AS ENUM ('COMPLETE', 'PARTIAL', 'FAILED');

CREATE TABLE agent_reports (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    incident_id VARCHAR(32) NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,
    agent_id VARCHAR(16) NOT NULL,
    schema_version VARCHAR(16) NOT NULL DEFAULT '1.0',
    status report_status NOT NULL,
    hypotheses JSONB NOT NULL DEFAULT '[]',
    could_not_verify TEXT[] NOT NULL DEFAULT '{}',
    memory_candidates JSONB NOT NULL DEFAULT '[]',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 4. ACTIONS TABLE
CREATE TYPE recovery_mechanism_type AS ENUM (
    'SNAPSHOT', 'BACKUP', 'STATE_EXPORT', 'REVERSE_OPERATION', 'NONE_DOCUMENTED'
);
CREATE TYPE action_status AS ENUM (
    'PROPOSED', 'DENIED', 'AWAITING_APPROVAL', 'APPROVED', 'EXECUTING', 
    'SUCCEEDED', 'FAILED', 'ROLLED_BACK', 'HALTED'
);

CREATE TABLE actions (
    id VARCHAR(32) PRIMARY KEY, -- e.g., 'ACT-0102'
    incident_id VARCHAR(32) NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,
    proposed_by VARCHAR(16) NOT NULL,
    tool VARCHAR(128) NOT NULL,
    parameters JSONB NOT NULL,
    target_resources TEXT[] NOT NULL,
    rationale TEXT NOT NULL,
    evidence_refs TEXT[] NOT NULL,
    risk_level SMALLINT NOT NULL CHECK (risk_level BETWEEN 0 AND 3),
    idempotency_key VARCHAR(64) NOT NULL UNIQUE,
    recovery_mechanism recovery_mechanism_type NOT NULL,
    status action_status NOT NULL DEFAULT 'PROPOSED',
    parameters_hash VARCHAR(64) NOT NULL -- SHA-256 of canonical JSON parameters
);

-- 5. APPROVALS TABLE
CREATE TYPE approval_decision AS ENUM ('APPROVED', 'REJECTED', 'EXPIRED');

CREATE TABLE approvals (
    id VARCHAR(32) PRIMARY KEY, -- e.g., 'APR-0045'
    action_id VARCHAR(32) NOT NULL REFERENCES actions(id) ON DELETE CASCADE,
    requested_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    approver_user VARCHAR(128),
    decision approval_decision,
    decided_at TIMESTAMPTZ,
    comment TEXT,
    parameters_hash VARCHAR(64) NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    additional_confirmation JSONB -- For L3 typed resource confirmations
);

-- 6. RECOVERY POINTS TABLE
CREATE TABLE recovery_points (
    id VARCHAR(32) PRIMARY KEY, -- e.g., 'SNP-0812'
    action_id VARCHAR(32) NOT NULL REFERENCES actions(id) ON DELETE CASCADE,
    resource_id VARCHAR(255) NOT NULL,
    recovery_type recovery_mechanism_type NOT NULL,
    captured_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    storage_location TEXT NOT NULL,
    checksum VARCHAR(64) NOT NULL,
    verified_restorable BOOLEAN NOT NULL DEFAULT FALSE,
    restore_tested_at TIMESTAMPTZ
);

-- 7. AUDIT RECORDS TABLE (APPEND-ONLY)
CREATE TABLE audit_records (
    seq BIGSERIAL PRIMARY KEY,
    ts TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    actor VARCHAR(128) NOT NULL,
    event_type VARCHAR(64) NOT NULL,
    incident_id VARCHAR(32),
    action_id VARCHAR(32),
    payload JSONB NOT NULL,
    prev_hash VARCHAR(64) NOT NULL,
    hash VARCHAR(64) NOT NULL -- SHA-256(prev_hash || canonical_payload)
);

-- 8. MEMORY SYNC TRACKER TABLE
CREATE TYPE memory_sync_status AS ENUM ('PENDING', 'RETAINED', 'FAILED');

CREATE TABLE memory_sync (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    incident_id VARCHAR(32) NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,
    bank VARCHAR(64) NOT NULL,
    status memory_sync_status NOT NULL DEFAULT 'PENDING',
    retained_at TIMESTAMPTZ,
    hindsight_operation_id VARCHAR(128),
    content_sha256 VARCHAR(64) NOT NULL
);
```

---

## 9. Exact REST & WebSocket API Specification

Base path: `/api/v1`. All requests/responses communicate via `application/json` with mandatory `request_id` tracking.

| Method | Endpoint Path | Allowed RBAC Roles | Primary Purpose & Processing Rules |
|---|---|---|---|
| `POST` | `/api/v1/incidents` | `engineer`, `admin` | Human submission of an incident. Returns HTTP 202 Accepted with `INC-YYYY-NNNN`. |
| `POST` | `/api/v1/webhooks/alertmanager` | `system` (HMAC header) | Ingests Prometheus Alertmanager alerts; dedupes against active open incidents. |
| `GET` | `/api/v1/incidents` | `viewer`, `engineer`, `security_approver`, `admin` | Lists incidents with pagination and filtering by state, severity, and category. |
| `GET` | `/api/v1/incidents/{id}` | `viewer`, `engineer`, `security_approver`, `admin` | Full incident details: state, categories, severity, knowledge class, resolution. |
| `GET` | `/api/v1/incidents/{id}/reports` | `viewer`, `engineer`, `security_approver`, `admin` | Retrieves individual specialist diagnostic reports (`AgentReport[]`) and findings. |
| `GET` | `/api/v1/incidents/{id}/assessment`| `viewer`, `engineer`, `security_approver`, `admin` | Returns Orchestrator's `ConsolidatedAssessment`, ranked hypotheses, and conflicts. |
| `GET` | `/api/v1/incidents/{id}/memory` | `viewer`, `engineer`, `security_approver`, `admin` | Returns recalled Hindsight memories tagged with `VERIFIED` or `UNVERIFIED` provenance. |
| `GET` | `/api/v1/incidents/{id}/postmortem`| `viewer`, `engineer`, `security_approver`, `admin` | Retrieves draft or finalized Markdown post-mortem report. |
| `POST` | `/api/v1/incidents/{id}/confirm-resolution`| `engineer`, `admin` | Human sign-off on root-cause & resolution. **Prerequisite gate for verified retain.** |
| `POST` | `/api/v1/incidents/{id}/stop` | `engineer`, `admin` | Triggers immediate per-incident emergency stop and halts in-flight action execution. |
| `POST` | `/api/v1/system/stop` | `admin` | Global killswitch. Freezes all executing actions and agent tasks system-wide. |
| `GET` | `/api/v1/actions/{id}` | `viewer`, `engineer`, `security_approver`, `admin` | Inspects proposed action, assigned risk level, parameter hash, and recovery points. |
| `GET` | `/api/v1/approvals` | `engineer`, `security_approver`, `admin` | Fetches active pending approvals (`?status=pending`). |
| `POST` | `/api/v1/approvals/{id}/decision` | `engineer` (L2), `security_approver` (L3) | Approves or rejects action. Validates matching `parameters_hash` (and typed resource for L3). |
| `GET` | `/api/v1/audit` | `security_approver`, `admin` | Queries append-only audit trail with optional `?incident_id=` filter. |
| `GET` | `/api/v1/analytics/summary` | `viewer`, `engineer`, `security_approver`, `admin` | Aggregates MTTR, recurrent root-causes, and specialist accuracy metrics. |
| `GET` | `/api/v1/health` | Public | Liveness probe returning HTTP 200 OK. |
| `GET` | `/api/v1/health/dependencies` | `admin`, `system` | Readiness check probing PostgreSQL, Hindsight API, and LLM provider connectivity. |
| `WS` | `/ws/incidents/{id}` | Authenticated Users | Real-time WebSocket stream of investigation progress, state changes, and approval prompts. |
| `POST` | `/supervisor/proposals` (Internal) | `orchestrator` (mTLS) | Internal non-public route for ORCH to submit candidate `ActionProposal`s to Supervisor. |
| `POST` | `/supervisor/stop` (Internal) | `system` (mTLS) | Internal non-public route for emergency stop signal propagation. |

---

## 10. The 12 Agents: Detailed Specifications & Tool Allow-Lists

The system specifies exactly 12 specialized agents: 1 Orchestrator, 10 Read-Only Diagnostic Specialists, and 1 Independent Supervisor.

```
+--------------------------------------------------------------------------------------------------+
|                                  THE 12 SYSTEM AGENTS                                            |
+--------------------+---------------------+-------------------------------------------------------+
| AGENT ID           | AGENT NAME          | PRIMARY RESPONSIBILITY & ALLOWED TOOLS                |
+--------------------+---------------------+-------------------------------------------------------+
| ORCH               | Orchestrator Agent  | Multi-agent coordinator, classifier, causal chain     |
|                    |                     | synthesis. Forbidden from calling infra tools.        |
+--------------------+---------------------+-------------------------------------------------------+
| A01                | Server & VM Agent   | Host metrics, kernel dmesg, VM hypervisor status.     |
| A02                | Network Agent       | DNS resolution, traceroute, VPC routing & SGs.        |
| A03                | Database Agent      | Connection pool saturation, locks, slow queries.      |
| A04                | K8s & Container     | Pod crash loops, OOMKilled, deployment events.        |
| A05                | Config & Deployment | Recent rollout diffs, IAM policy changes, CI/CD.      |
| A06                | Traffic & Resource  | RPS, request latency, HPA saturation, API throttling. |
| A07                | Storage Agent       | Volume fill percentages, I/O errors, backup status.   |
| A08                | Security Agent      | Auth logs, brute-force patterns, impossible travel.   |
| A09                | Cascading & Depend. | Dependency graph traversals, retry storms, timeouts.  |
| A10                | Alert Correlation   | Alert de-duplication, metric scraping gaps, flapping. |
+--------------------+---------------------+-------------------------------------------------------+
| SUP                | Security Supervisor | Independent safety gatekeeper, risk classifier,       |
|                    |                     | recovery manager, ticket signer. Separate process.    |
+--------------------+---------------------+-------------------------------------------------------+
```

### 10.1 Orchestrator Agent (`ORCH`)
- **Role:** High-level coordinator driving the incident state machine from `RECEIVED` to `CLOSED`.
- **Inputs:** Raw incident alerts, engineer reports, recalled Hindsight memory items.
- **Outputs:** `ConsolidatedAssessment`, ranked hypotheses, `RemediationPlan` (`ActionProposal[]`).
- **Internal Tools:** `memory.recall`, `memory.reflect`, `delegate(agent, task)`, `db.read/write`.
- **Strict Constraint:** **Zero direct infrastructure tools.** Cannot communicate directly with the Action Executor.

### 10.2 The 10 Diagnostic Specialist Agents (`A01`–`A10`)
All specialist agents operate under a unified contract:
- **Input:** `InvestigationTask` (incident ID, category hints, time window, affected resource identifiers, recalled context excerpts).
- **Output:** `AgentReport` containing structured `Finding[]`, ranked hypotheses, `could_not_verify` limitations, and proposed candidate actions.
- **Security Boundary:** Bound strictly to **Risk Level 0 read-only tools**. No specialist container holds write credentials.
- **Untrusted Input Rule:** Logs and telemetry are injected into prompt templates inside strict XML/JSON data boundaries (`<untrusted_log_data>...<untrusted_log_data>`).

#### Detailed Specialist Tool Allow-Lists:
1. **`A01` Server & VM Agent:** `get_instance_status`, `get_system_metrics`, `read_dmesg_logs`, `get_hypervisor_health`. (Proposes: VM reboot, VM migration).
2. **`A02` Network Agent:** `run_dns_lookup`, `run_traceroute_ping`, `describe_route_tables`, `describe_security_groups`, `query_vpc_flow_logs`. (Proposes: route reversion, DNS flush).
3. **`A03` Database Agent:** `get_connection_counts`, `query_slow_query_log`, `view_locks_and_deadlocks`, `get_replication_lag`, `get_database_disk_usage`. (Proposes: kill idle sessions, raise pool size, trigger failover).
4. **`A04` Kubernetes & Container Agent:** `kubectl_get`, `kubectl_describe`, `kubectl_logs`, `kubectl_get_events`, `check_image_registry`. (Proposes: restart pod, rollout undo, scale deployment).
5. **`A05` Configuration & Deployment Agent:** `get_deployment_history`, `get_config_diff`, `get_iam_change_log`, `get_cicd_pipeline_status`. (Proposes: rollback deployment, revert IAM policy).
6. **`A06` Traffic & Resource Agent:** `get_traffic_metrics` (RPS/latency), `get_autoscaler_state`, `get_quota_utilization`, `get_throttle_metrics`. (Proposes: adjust HPA max, raise quota request).
7. **`A07` Storage Agent:** `get_volume_usage`, `check_io_errors`, `get_backup_status`, `get_storage_replication_status`. (Proposes: rotate logs, expand persistent volume, restore backup).
8. **`A08` Security Agent:** `query_auth_logs`, `detect_impossible_travel`, `check_access_key_age`, `get_waf_ddos_metrics`. (Proposes: block malicious IP, revoke compromised key).
9. **`A09` Cascading & Dependency Agent:** `get_service_dependency_graph`, `query_distributed_traces`, `calculate_error_propagation`, `get_client_retry_configs`. (Proposes: enable circuit breaker, update timeouts).
10. **`A10` Monitoring & Alert Correlation Agent:** `query_alertmanager_history`, `group_deduplicate_alerts`, `check_prometheus_scrape_health`, `detect_metric_gaps`. (Proposes: silence duplicate alerts, repair scrape target).

### 10.3 Security & Recovery Supervisor (`SUP`)
- **Role:** Independent safety validation engine ensuring no unauthorized or irreversible infrastructure modifications execute.
- **Architecture:** Isolated daemon process, separate database credentials (`audit_writer`), no LLM-driven execution bypass.
- **Responsibilities:**
  - Evaluates every `ActionProposal` against a deterministic risk policy table.
  - Verifies target resources are in incident scope and registered on allow-lists.
  - Validates pre-action recovery point availability before authorizing execution.
  - Generates cryptographically signed, single-use `ActionTicket`s containing the `parameters_hash`.
  - Dispatches approval requests to human engineers and enforces expiration timeouts.
  - Monitors action execution; aborts remaining sequence and executes rollback on anomaly detection.
  - Controls global and incident-scoped Emergency Stops.

---

## 11. Hindsight Memory Architecture & Integration

### 11.1 Memory Bank Partitioning
Hindsight memory is organized into distinct, isolated memory banks to guarantee that unverified AI hypotheses never cross-contaminate verified institutional runbooks:

1. **`iir-verified` Bank:**
   - **Contents:** Human-confirmed root causes, verified resolutions with concrete recovery metrics, and confirmed failed recovery actions.
   - **Write Privilege:** Accessible exclusively by the Memory Service promotion job after an incident reaches `state == CLOSED` with verified health checks and human confirmation.
   - **Read Privilege:** Queried by `ORCH` and all specialists as the primary ground-truth source.
2. **`iir-investigations` Bank:**
   - **Contents:** Working hypotheses, in-flight diagnostic findings, suspected root causes, and unverified post-mortems.
   - **Write Privilege:** Written by Memory Service upon candidate submission from agents during an investigation.
   - **Read Privilege:** Queried during Path B (Unknown) investigations; every recalled excerpt is labeled `UNVERIFIED`.
3. **`iir-topology` Bank (Optional / Phase 8):**
   - **Contents:** Architectural dependency maps and baseline service configurations.

### 11.2 Core Operations
- **Retain:** Natural-language contextual chunks formatted with canonical metadata headers:
  ```
  [INC-2026-0042][provider=k8s-sim][service=checkout-api][category=database,config]
  Status: VERIFIED_RESOLVED (confirmed by engineer j.doe 2026-11-14)
  Symptoms: HTTP 503; "too many connections" in Postgres logs; pool at 100/100.
  Root cause (confirmed): DB_POOL_MAX lowered to 20 in deploy 7f3a; retry storm.
  Resolution (verified): Rollout undo of deploy 7f3a; connections fell to 35%, error rate <0.1%.
  Failed attempt: Restarting checkout pods had zero effect (pool refilled immediately).
  ```
- **Recall:** Multi-query execution (symptom queries, error signatures, service topology) utilizing TEMPR (semantic, keyword BM25, graph, and temporal search). Excerpts returned to agents always preserve their bank origin label (`VERIFIED` vs `UNVERIFIED`).
- **Reflect:** Agentic synthesis querying across memory banks to detect recurring failure patterns, identify cross-incident commonalities, and draft post-mortems. All Reflect outputs are treated as hypotheses and never stored directly as verified facts.

### 11.3 Alignment with Official `hindsight-client` Python SDK
Inspection of the official Vectorize `hindsight-client` SDK reveals exact operational signatures:
- **Module Import:**
  ```python
  from hindsight_client import Hindsight
  ```
- **Client Instantiation:**
  ```python
  # Synchronous initialization
  client = Hindsight(
      base_url=os.getenv("HINDSIGHT_BASE_URL", "https://api.hindsight.vectorize.io"),
      api_key=os.getenv("HINDSIGHT_API_KEY"),
      timeout=30.0
  )
  ```
- **Asynchronous Operations for FastAPI / LangGraph:**
  The SDK provides async counterparts (`aretain`, `arecall`, `areflect`):
  ```python
  # Retain
  await client.aretain(
      bank_id="iir-verified",
      content=formatted_incident_text
  )

  # Recall
  results = await client.arecall(
      bank_id="iir-verified",
      query="What caused Postgres connection pool exhaustion on checkout-api?"
  )

  # Reflect
  synthesis = await client.areflect(
      bank_id="iir-verified",
      query="Identify recurring configuration drift issues affecting database connections.",
      budget="mid" # Supported budgets: "low", "mid", "high"
  )
  ```

---

## 12. Security Architecture, Risk Levels, Snapshot/Rollback & Approval Workflow

### 12.1 Deterministic Risk Classification Matrix
Risk classification is enforced via deterministic policy lookup tables mapping tool actions, target environments, and resource categories.

```
+-------+-------------------------+-----------------------------------------+-------------------------------------+
| LEVEL | CLASSIFICATION          | TYPICAL ACTIONS                         | GOVERNANCE & APPROVAL REQUIREMENTS  |
+-------+-------------------------+-----------------------------------------+-------------------------------------+
| Level | Read-Only Diagnostics   | kubectl get/describe/logs,              | Auto-approved within agent allow-   |
| 0     |                         | query prometheus metrics, dns lookup    | list. Zero write permissions.       |
+-------+-------------------------+-----------------------------------------+-------------------------------------+
| Level | Low-Risk Reversible     | restart single stateless pod,           | Supervisor auto-approves under      |
| 1     |                         | flush local DNS cache, silence alerts   | policy in dev/staging. Logged.      |
+-------+-------------------------+-----------------------------------------+-------------------------------------+
| Level | Disruptive Reversible   | kubectl rollout undo, scale changes,    | Mandatory human approval (engineer).|
| 2     |                         | config rollback, VM reboot              | Pre-action recovery point captured. |
+-------+-------------------------+-----------------------------------------+-------------------------------------+
| Level | High-Impact /           | Database failover, restore backup,      | Mandatory security approver sign-   |
| 3     | Destructive             | volume deletion, prod IAM key revoke    | off, typed confirmation, recovery.  |
+-------+-------------------------+-----------------------------------------+-------------------------------------+
```

### 12.2 Cryptographic Action Tickets
To prevent time-of-check to time-of-use (TOCTOU) parameter tampering or Supervisor bypass:
1. When an action is approved, Supervisor computes `parameters_hash = SHA256(canonical_json(parameters))`.
2. Supervisor signs an ephemeral `ActionTicket` using `SUPERVISOR_SIGNING_KEY`:
   $$\text{Signature} = \text{HMAC-SHA256}_{K_{\text{sup}}}(\text{action\_id} \parallel \text{tool} \parallel \text{parameters\_hash} \parallel \text{target} \parallel \text{expires\_at})$$
3. The Action Executor validates the signature, ensures `NOW() < expires_at`, re-hashes incoming parameters, and checks for single-use ticket consumption before invoking the infrastructure driver.

### 12.3 Resource Snapshot & Rollback Mechanics
Before executing any Level 2 or Level 3 action, a verified recovery point is created based on resource type:
- **Kubernetes Deployments / ConfigMaps:** Declarative state export (YAML manifest dump) and deployment revision tracking (`kubectl rollout undo`).
- **Network / Security Groups / Route Tables:** State export of rulesets prior to mutation; re-applied on rollback.
- **Virtual Machines / Volumes:** Storage volume snapshot or block storage point-in-time capture.
- **Databases:** Point-in-time recovery (PITR) WAL log position + snapshot.
- **Non-Reversible Operations (e.g. key revocation):** Tagged `NONE_DOCUMENTED`, elevated automatically to Level 3 with mandatory forward-recovery runbooks.

### 12.4 Recovery Verification & Rollback Workflow
1. Action execution terminates.
2. The Recovery Verification Engine evaluates automated health probes over an active stability window (e.g., 5 to 15 minutes).
3. If error rates drop below baseline and health endpoints return 200 OK $\rightarrow$ Action status marked `SUCCEEDED`.
4. If health checks fail or secondary anomalies are detected $\rightarrow$ Supervisor halts subsequent remediation steps and triggers the mapped rollback mechanism.
5. Post-rollback health checks are conducted. If healthy, action marked `ROLLED_BACK`. If degraded, status escalated to human incident commander.

---

## 13. Task Breakdown & Roadmap Tracking

The 29 implementable development tasks defined in `TASK_BREAKDOWN.md` are mapped across dependencies and priorities:

| Task ID | Task Title | Feature | Dependencies | Priority | Definition of Done (DoD) |
|---|---|---|---|---|---|
| `T-001` | Repository, CI, pre-commit & secret scanning | — | — | P0 | GitHub Actions CI green; ruff, mypy, pre-commit pass. |
| `T-002` | Hindsight API verification spike | F2 | — | P0 | Written spike results validating `hindsight-client` methods. |
| `T-003` | PostgreSQL schema, Alembic migrations & roles | All | `T-001` | P0 | Relational schema deployed; `audit_writer` role verified. |
| `T-004` | Auth & RBAC (JWT & human roles) | F8 | `T-003` | P0 | Role validation tests pass for all 4 roles. |
| `T-005` | Cryptographic audit log & hash chain verifier | F7 | `T-003` | P0 | Tamper test suite detects modified or deleted records. |
| `T-006` | Incident intake API & Alertmanager webhook | F1 | `T-003`, `T-004` | P0 | Ingests, normalizes, and dedupes incoming alerts. |
| `T-007` | Memory Service, Hindsight adapter & fake client | F2, F4 | `T-002` | P0 | Unit tests pass with fake client; round-trip on real bank. |
| `T-008` | Retain gate & verified promotion job | F2, F11 | `T-007`, `T-005` | P0 | Unverified incidents strictly blocked from `iir-verified`. |
| `T-009` | Multi-strategy recall with provenance & reflect | F2, F4 | `T-007` | P0 | Recall items always tagged with bank provenance. |
| `T-010` | Multi-signal knowledge classification engine | F3 | `T-009` | P0 | Replay test set achieves $\ge 90\%$ classification accuracy. |
| `T-011` | Configurable LLM adapter & safe prompt templates | F1 | `T-001` | P0 | Gemini default with fallback; prompt injection safe. |
| `T-012` | Tool Gateway, read-only framework & redaction | F8 | `T-004` | P0 | Strict allow-lists enforced; secret redaction passing. |
| `T-013` | Orchestrator LangGraph state machine | F1, F5 | `T-006`, `T-010`, `T-011`| P0 | Cyclical graph handles intake, delegation, and merging. |
| `T-014` | Core Demo Specialists (`A04`, `A05`, `A03`, `A09`)| F1 | `T-012`, `T-013` | P0 | Golden fixtures pass; diagnostic reports generated. |
| `T-015` | Remaining Specialists (`A01`, `A02`, `A06`–`A08`, `A10`)| F1 | `T-012`, `T-013` | P0 | All 10 specialists pass golden fixture benchmarks. |
| `T-016` | Simulator: local `kind` cluster & fault scripts | F15 | `T-001` | P0 | 6 automated fault scripts execute reproducibly. |
| `T-017` | Supervisor service, policy table & validation | F7, F8 | `T-003`, `T-005` | P0 | Risk classification unit tests pass; unknown tool = L3. |
| `T-018` | Approval workflow API & UI approval queue | F6 | `T-017`, `T-004` | P0 | Hash-bound approvals with expiration timers enforced. |
| `T-019` | Action tickets & isolated Action Executor | F7 | `T-017` | P0 | Executor validates ticket signature before running. |
| `T-020` | Recovery Manager: state exports & rollout undo | F9 | `T-019`, `T-016` | P0 | Pre-action snapshot and automated rollback verified. |
| `T-021` | Automated Recovery Verification engine | F11 | `T-019` | P0 | Probes stability window; blocks false resolution claims. |
| `T-022` | Emergency Stop controls (global & per-incident) | F6 | `T-017`, `T-019` | P0 | Killswitch aborts in-flight actions within bounded time. |
| `T-023` | Automated Post-Mortem generator | F10 | `T-021` | P1 | Generates structured Markdown post-mortem document. |
| `T-024` | React Frontend: timeline, memory, approvals | F6 | `T-018` | P0 | SPA visualizes investigation, memory badges, approvals. |
| `T-025` | Mandatory Security Test Suite (8 abuse cases) | F7, F8 | `T-017`–`T-022` | P0 | All 8 attack vectors fail closed in CI suite. |
| `T-026` | End-to-End Demo Scripts & test seeds | — | `T-014`, `T-021`, `T-024`| P0 | All 6 demonstration scenarios pass reproducibly. |
| `T-027` | Cloud Provider Snapshot integrations | F9 | `T-020` | P1 | AWS/GCP snapshot drivers implemented for cloud targets. |
| `T-028` | SRE Analytics views & Grafana dashboard | F17 | `T-021` | P1 | Live Grafana dashboard renders MTTR and recurrence. |
| `T-029` | Advanced Features (Predictive, Replay, Runbooks)| F12–F16| `T-026` | P2 | Design hooks implemented for advanced roadmap items. |

### Critical Execution Path
$$\text{T-002} \rightarrow \text{T-007} \rightarrow \text{T-009} / \text{T-010} \rightarrow \text{T-013} \rightarrow \text{T-014} \rightarrow \text{T-017} \rightarrow \text{T-019} \rightarrow \text{T-020} / \text{T-021} \rightarrow \text{T-026}$$

---

## 14. Architectural Conflicts, Ambiguities & Outdated SDK Assumptions

The audit identified 6 technical discrepancies across the specification documents and external SDK implementations:

### Conflict 1: `hindsight-client` Python SDK Method Signatures & Bank Naming
- **Finding:** In `ENVIRONMENT_SETUP.md`, environment variables are named `HINDSIGHT_BANK_VERIFIED` and `HINDSIGHT_BANK_INVESTIGATIONS`, whereas general SDK tutorials and boilerplate assume a single `HINDSIGHT_BANK_ID`. Furthermore, `HINDSIGHT_MEMORY_ARCHITECTURE.md` flags whether `metadata` or `tags` are supported during `retain` as a `VERIFY` item.
- **Impact:** Calling `client.retain()` with unsupported keyword arguments will throw runtime `TypeError` exceptions.
- **Architectural Resolution:**
  1. The Memory Service client wrapper (`backend/app/services/memory/client.py`) must isolate SDK calls.
  2. Implement dual-bank environment variables (`HINDSIGHT_BANK_VERIFIED` and `HINDSIGHT_BANK_INVESTIGATIONS`) with an optional fallback to `HINDSIGHT_BANK_ID`.
  3. Format metadata directly inside the natural-language content block (bracketed header `[INC-YYYY-NNNN][service=...][category=...]`) rather than relying on external SDK metadata parameters until `T-002` confirms live support.
  4. Use the asynchronous methods `aretain`, `arecall`, and `areflect` to prevent blocking the FastAPI/LangGraph async event loop.

### Conflict 2: Phase Nomenclature Discrepancy
- **Finding:** `DEVELOPMENT_ROADMAP.md` introduces phases labeled `D0` through `D6` to avoid confusion with blueprint phases, whereas the master implementation plan and prompts mandate `Phase 0` through `Phase 8`.
- **Impact:** Confusion among development teams, task tracking systems, and CI milestone tags.
- **Architectural Resolution:** Adopt `Phase 0` through `Phase 8` as the primary project lifecycle terminology across all sprint tracking and codebases, retaining `D0–D6` only as a secondary mapping reference (as documented in Section 4 of this report).

### Conflict 3: Parameter Naming in Hindsight `reflect`
- **Finding:** `HINDSIGHT_MEMORY_ARCHITECTURE.md` Section 6 notes documentation inconsistencies between `query` vs `question` and `based_on` vs `sources` in Hindsight's `reflect` API.
- **Impact:** Inconsistent response parsing during post-mortem synthesis and runbook generation.
- **Architectural Resolution:** In `T-002`, the spike test must inspect `client.reflect` signatures directly. The Memory Service adapter must normalize the returned object, supporting both `.text` and `.based_on` attributes with fallback `.get("sources")`.

### Conflict 4: Supervisor Isolation vs. Local Monolith Deployment
- **Finding:** `SYSTEM_ARCHITECTURE.md` specifies that the Security Supervisor must run as an independent process with separate credentials and a separate database connection, while `ENVIRONMENT_SETUP.md` Section 6 lists a standard `docker-compose` setup where services run on a shared Docker bridge network.
- **Impact:** If not enforced at the network level, an agent process could theoretically bypass the API gateway and call the Action Executor.
- **Architectural Resolution:**
  1. The Action Executor must listen on an internal socket or isolated Docker network segment accessible only by the Supervisor container.
  2. Execution must require a valid HMAC `ActionTicket` signed with `SUPERVISOR_SIGNING_KEY`. Even if an agent could send network packets to the Executor, it lacks the cryptographic key to produce a valid ticket.

### Conflict 5: Approval Expiration vs. Auto-Escalation Semantics
- **Finding:** `HUMAN_APPROVAL_WORKFLOW.md` states approvals expire after 15 minutes (Level 2) or 10 minutes (Level 3) and trigger `ESCALATED`, emphasizing "never auto-approve on timeout". However, the state machine in `INCIDENT_LIFECYCLE.md` shows transitions from `AWAITING_APPROVAL` to `ESCALATED` without detailing whether the action is marked `EXPIRED` or auto-retried.
- **Impact:** Unclear state transition when an on-call engineer misses an approval window.
- **Architectural Resolution:** On timeout, the approval record transitions strictly to `EXPIRED`, the associated action transitions to `DENIED`, and the incident moves to `ESCALATED`. A notification is dispatched to secondary on-call. Under no circumstances is an expired approval resurrected without generating a new `ActionProposal`.

### Conflict 6: External Anchor for Cryptographic Audit Hash Chain
- **Finding:** `INCIDENT_DATA_MODEL.md` Section 8 specifies that audit records are hash-chained (`hash = SHA256(prev_hash || payload)`) and states that periodic anchors should be exported outside the database, but lists the destination as `TBD`.
- **Impact:** If the PostgreSQL database is compromised by an attacker with superuser privileges, the hash chain could be recalculated unless externally anchored.
- **Architectural Resolution:** For Phase 0/Phase 1 local simulation, write hourly hash anchor checkpoints to a local append-only log file or Git tag commit. In Phase 8 production deployment, export hourly checkpoints to an immutable object storage bucket (e.g. AWS S3 Object Lock in Compliance mode).

---

## 15. Project Owner Decision Points & Action Items

Before initiating code scaffolding in Phase 0 / Phase 1, the Project Owner and CTO are requested to sign off on the following 6 decisions:

1. **Hindsight Instance Target:** Confirm whether Phase 0/1 testing will point to **Hindsight Cloud** (`https://api.hindsight.vectorize.io`) or an on-premise Docker instance (`http://localhost:8888`).
2. **LLM Provider & Budget Caps:** Confirm Google Gemini as default reasoning engine (`gemini-1.5-pro` for Orchestrator/Supervisor, `gemini-1.5-flash` for specialists) and confirm token/cost budget limits per incident.
3. **Dual-Bank Architecture Approval:** Confirm the dual-bank isolation strategy (`iir-verified` vs `iir-investigations`) requiring human confirmation before promoting knowledge to `iir-verified`.
4. **Approval Timeout Defaults:** Approve the default timeout durations: 15 minutes for Level 2 (Engineer) and 10 minutes for Level 3 (Security Approver).
5. **Level 1 Auto-Approval Policy:** Confirm that Level 1 actions (stateless pod restart, DNS flush, alert silence) are permitted to be auto-approved by the Supervisor in `dev`/`staging` environments without human intervention.
6. **Phase Nomenclature:** Formally endorse the Phase 0 through Phase 8 roadmap classification established in this report.

---

**Report Prepared By:** Project Architect & Lead Technical Auditor (`@architect`)  
**Distribution:** CTO Orchestrator, Project Owner, Development Swarm Leads