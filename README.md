# Cloud Infrastructure Incident Intelligence & Autonomous Recovery System

A multi-agent **Cloud Infrastructure Incident Intelligence & Autonomous Recovery System** built with **FastAPI**, **LangGraph**, **Hindsight Persistent Memory**, **PostgreSQL 16**, and an isolated **Security & Recovery Supervisor**.

The system ingests infrastructure incidents and Alertmanager webhooks, recalls institutional knowledge from Hindsight (`retain` / `recall` / `reflect`), dispatches **10 domain-specialist diagnostic agents (`A01`–`A10`)** through a strict read-only Tool Gateway, enforces deterministic risk gating and human approvals via an independent **Supervisor (`SUP`)**, executes remediations with single-use HMAC-SHA256 `ActionTicket`s backed by pre-action recovery snapshots (`SNP-...`), and generates automated blameless post-mortems and intelligent runbooks.

---

## Architecture Overview

```
                      +-----------------------------+
                      |   Alertmanager / Engineer   |
                      +--------------+--------------+
                                     |
                                     v
+-------------------------------------------------------------------------+
|                    FastAPI Backend (/api/v1)                            |
|  - JWT Auth & 4-Role RBAC (viewer, engineer, security_approver, admin)  |
|  - LangGraph Orchestrator (ORCH): Classify -> Recall -> Route -> Merge  |
|  - Intelligence Layer: Causal Graph, Runbooks, Impact, Post-Mortems     |
+--------+---------------------------+---------------------------+--------+
         |                           |                           |
         v                           v                           v
+------------------+      +----------------------+     +------------------+
|  10 Specialists  |      | Hindsight Memory     |     | PostgreSQL 16 /  |
|   (A01 - A10)    |      | (Dual-Bank Isolation)|     | SHA-256 Audit    |
|  43 Read-Only L0 |      | - iir-verified       |     | Hash Chain       |
|  Diagnostic Tools|      | - iir-investigations |     | (Append-Only)    |
+------------------+      +----------------------+     +------------------+
                                     |
                                     v
+-------------------------------------------------------------------------+
|              Independent Security & Recovery Supervisor (SUP)           |
|  - Deterministic Risk Policy Table (Levels 0-3, monotonic safety)       |
|  - Human Approval Workflow (L2 15m / L3 10m expiry + parameter hash)    |
|  - Single-Use HMAC-SHA256 ActionTickets (TOCTOU + anti-replay)          |
|  - Pre-Action Snapshots (SNP-...) & Automated Rollback on Regression    |
|  - Per-Incident & Global Emergency Stop Killswitches                    |
+-------------------------------------------------------------------------+
```

### The 12-Agent Fleet

| Agent ID | Role | Domain / Responsibility |
| :--- | :--- | :--- |
| **`ORCH`** | Orchestrator | Classifies incidents, queries Hindsight, routes to specialists in parallel, synthesizes assessments (strictly forbidden from calling infra tools directly) |
| **`A01`** | Server & VM Agent | Host metrics, instance status, kernel `dmesg` logs, hypervisor health |
| **`A02`** | Network Agent | DNS lookups, traceroute/ping, route tables, security groups, VPC flow logs |
| **`A03`** | Database Agent | Connection pools, slow query logs, locks/deadlocks, replication lag, DB disk usage |
| **`A04`** | Kubernetes & Container Agent | Pod statuses, `kubectl describe`/`logs`/events, image registry checks |
| **`A05`** | Configuration & Deployment Agent | Deployment history, ConfigMap/env diffs, IAM change logs, CI/CD status |
| **`A06`** | Traffic & Resource Agent | RPS/latency/5xx metrics, HPA autoscaler state, regional quotas, throttling |
| **`A07`** | Storage Agent | PVC/disk usage, block I/O errors, backup status, storage replication |
| **`A08`** | Security Incident Agent | Auth logs, impossible travel detection, IAM key age, WAF/DDoS metrics |
| **`A09`** | Cascading Failure & Dependency Agent | Service dependency graph, distributed traces, error amplification, retry configs |
| **`A10`** | Monitoring & Alert Correlation Agent | Alertmanager history, alert deduplication, Prometheus scrape health, metric gaps |
| **`SUP`** | Security & Recovery Supervisor | Deterministic policy enforcement, approvals, snapshots, signed ticket execution, verification & rollback |

---

## Key Capabilities (Phases 0–8 Complete)

- **Dual-Bank Persistent Memory (`backend/app/services/memory/`)**:
  - `iir-verified`: Stores only human-confirmed resolutions (`state == CLOSED`, `verification_status == PASSED`, `human_confirmation` present) enforced by `RetainGate` with SHA-256 deduplication.
  - `iir-investigations`: Stores unverified working hypotheses and cross-agent insights.
  - Multi-signal `KnowledgeClassifier` differentiates `KNOWN`, `RELATED`, and `UNKNOWN` incidents, and `FakeHindsightClient` enables deterministic offline/CI testing.
- **Security, RBAC & Tamper-Evident Audit (`backend/app/core/security.py`, `backend/app/services/audit/`)**:
  - JWT authentication with 4 human roles (`viewer`, `engineer`, `security_approver`, `admin`) plus `system`.
  - Append-only SHA-256 hash-chained `audit_records` table with sequence gap detection and external checkpoint export.
  - Prompt-injection delimiters (`<untrusted_log_data>`) and secret redaction across logs and tool outputs.
- **Independent Security & Recovery Supervisor (`supervisor/`)**:
  - Deterministic Risk Policy Table (Levels 0–3): LLM proposals cannot downgrade risk; unknown tools and `NONE_DOCUMENTED` recovery mechanisms default to Level 3.
  - Level 1 auto-approval in `dev`/`staging`; Level 2 (15m TTL) and Level 3 (10m TTL, `security_approver`/`admin` role + typed resource confirmation) human approvals bound to `parameters_hash`.
  - Pre-action recovery snapshots (`SNP-...`), single-use HMAC-SHA256 `ActionTicket`s, post-action stability verification, automated rollback on regression, and per-incident/global emergency stops.
- **Advanced Incident Intelligence (`backend/app/services/intelligence/`)**:
  - Multi-tier Root-Cause Correlation (`ROOT_CAUSE` $\rightarrow$ `PROPAGATION_HOP` $\rightarrow$ `SURFACE_SYMPTOM`) with Hindsight `reflect` synthesis and anti-pattern extraction.
  - Cross-Agent Knowledge Sharing Bus (`CrossAgentKnowledgeBus`), Intelligent 5-phase Runbook Generator, Change Impact & Blast-Radius Analyzer, and Automated Blameless Post-Mortem Generator (`T-023`).
- **React SRE Command Center, WebSockets & SRE Analytics (`frontend/`, `backend/app/api/websocket.py`)**:
  - Dark-mode React + TypeScript + Tailwind UI with interactive RBAC role switcher, one-click hackathon presets, live WebSocket incident streaming (`/ws/incidents/{id}`), Hindsight provenance badges, L2/L3 approval modal, and SRE analytics dashboard (`/api/v1/analytics/summary`).
- **Advanced Reliability & Chaos Engineering (`backend/app/services/advanced/`, `sim/`)**:
  - Linear-trend Predictive Failure Detection, Incident Replay with Hindsight memory evolution, Safe Non-Prod Failure Simulator (`sim/kind.yaml` & fault scripts), Agent Behavior & Drift Monitor, and SLA Error-Budget Estimator.

---

## Repository Structure

```text
.
├── backend/                  # FastAPI backend, LangGraph orchestrator, 10 specialists, intelligence, ORM models
│   ├── alembic/              # Database migration configuration
│   └── app/
│       ├── agents/           # LangGraph workflow & A01-A10 specialist agents
│       ├── api/v1/           # REST endpoints (incidents, actions, approvals, audit, system, webhooks, health)
│       ├── core/             # Pydantic SecretStr config, secret-redacting logging, JWT/RBAC security
│       ├── db/               # SQLAlchemy 2.0 async engine & 8 ORM models
│       ├── schemas/          # Pydantic v2 wire schemas
│       └── services/         # Memory (Hindsight), LLM adapter, Tool Gateway (43 tools), Audit, Intelligence
├── supervisor/               # Isolated Security & Recovery Supervisor microservice
│   └── app/
│       ├── controls/         # Per-incident & global emergency stop killswitches
│       ├── executor/         # Ticket-authenticated ActionExecutor & RollbackOrchestrator
│       ├── policy/           # Deterministic risk table & proposal validator
│       ├── signer/           # Single-use HMAC-SHA256 ActionTicket signer
│       ├── snapshot/         # Pre-action recovery point (SNP-...) manager
│       └── verifier/         # Post-action health & SLO verification engine
├── frontend/                 # Vite + React + TypeScript + Tailwind SRE Command Center UI
├── sim/                      # kind cluster config & fault-injection scripts
├── scripts/                  # PostgreSQL init script & live hackathon demo runner CLI
├── tests/                    # Automated test suite (97 tests across unit, memory, security & scenarios)
├── docs/                     # Complete architectural specifications, audit report, and task breakdown
├── docker-compose.yml        # PostgreSQL 16, Prometheus, and Grafana local stack
├── pyproject.toml            # Python project metadata, pytest, ruff, and mypy config
└── .env.example              # Environment variable template
```

---

## Tech Stack

- **Backend & Agents:** Python 3.11+, FastAPI, LangGraph, LangChain Core, Pydantic v2, `hindsight-client`
- **Database & Migrations:** PostgreSQL 16 (`asyncpg`), SQLAlchemy 2.0 (Async), Alembic (`aiosqlite` for in-memory tests)
- **Security:** `PyJWT` (HS256), HMAC-SHA256 single-use action tickets, SHA-256 hash-chained audit log
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, Lucide Icons
- **Observability & Dev Infra:** Docker Compose (PostgreSQL 16, Prometheus v2.51, Grafana 10.4)
- **Testing & Quality:** `pytest`, `pytest-asyncio`, `httpx`, `ruff`, `mypy`

---

## Quickstart & Hackathon Demo Guide

### 1. Prerequisites
- Python `>= 3.11`
- Docker & Docker Compose (optional for local PostgreSQL/Prometheus/Grafana; tests and the demo script run standalone with in-memory SQLite and `FakeHindsightClient`)
- Node.js `>= 18` (for the React SRE Command Center dashboard)

### 2. Environment Setup & Dependencies
```bash
cp .env.example .env
pip install -r requirements.txt
```

### 3. Run Local Infrastructure (Optional)
```bash
docker compose up -d
```
This starts PostgreSQL 16 (`localhost:5432` with `app_user` and `audit_writer` roles via `scripts/init-db.sql`), Prometheus (`localhost:9090`), and Grafana (`localhost:3000`).

### 4. Start the Services
```bash
# FastAPI Backend (port 8000)
uvicorn backend.main:app --reload --port 8000

# Independent Security & Recovery Supervisor (port 8001)
uvicorn supervisor.main:app --reload --port 8001

# React SRE Command Center Dashboard (port 5173)
cd frontend && npm install && npm run dev
```

---

## Running Tests & Live Hackathon Demo

### Full Automated Test Suite (`97 passed`)
All tests run deterministically offline using in-memory SQLite (`sqlite+aiosqlite:///:memory:`) and `FakeHindsightClient`:

```bash
python -m pytest -v
```

**Test Breakdown (97 tests total):**
- `tests/unit/test_foundation.py` (5 tests) — Health probes, `SecretStr` masking, log redaction, supervisor isolation
- `tests/memory/test_hindsight_memory.py` (10 tests) — Dual-bank isolation, `RetainGate`, SHA-256 dedupe, `Recall` provenance, `Reflect`, `KnowledgeClassifier`
- `tests/unit/test_db_rbac_audit.py` (8 tests) — 8 ORM models, canonical parameter hashing, JWT/RBAC, SHA-256 audit tamper & deletion detection
- `tests/unit/test_orchestrator_and_api.py` (10 tests) — Prompt injection defense, Tool Gateway allowlists, LangGraph workflow, incident CRUD & Alertmanager dedupe
- `tests/unit/test_first_five_specialists.py` (8 tests) — Specialists `A01`–`A05` and multi-agent DB/Config correlation
- `tests/unit/test_remaining_five_specialists.py` (8 tests) — Specialists `A06`–`A10`, all 43 tools registered, cascading failure collaboration
- `tests/unit/test_supervisor_and_recovery.py` (10 tests) — Deterministic policy, L1–L3 approvals, HMAC tickets, snapshots, automatic rollback, emergency stops
- `tests/unit/test_advanced_incident_intelligence.py` (8 tests) — Causal chain, Hindsight `reflect`, knowledge bus, 5-phase runbooks, change impact, automated post-mortems
- `tests/unit/test_analytics_websocket_and_ui.py` (8 tests) — SRE analytics, role token issuance, action/snapshot listing, WebSocket telemetry, UI component checks
- `tests/unit/test_advanced_features.py` (8 tests) — Predictive detection, incident replay, failure simulator, agent drift monitoring, SLA error-budget burn
- `tests/security/test_security_abuse_suite.py` (8 tests) — Mandatory adversarial abuse & red-team suite (`T-025`)
- `tests/scenarios/test_demo_scenarios.py` (6 tests) — End-to-end hackathon demonstration scenarios 1–6 (`T-026`)

### 6-Scenario Live Demo Runner CLI
Execute all 6 hackathon scenarios sequentially and verify the cryptographic audit chain:
```bash
python scripts/run_demo_scenarios.py
```

---

## Key API Endpoints (`/api/v1` & `/ws`)

| Method | Endpoint | Roles | Purpose |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/auth/token` | Dev/Staging | Issue role-scoped JWT for interactive RBAC switching |
| `GET` | `/api/v1/health`, `/health/dependencies` | Public | Liveness & dependency readiness |
| `POST` | `/api/v1/incidents` | `engineer`, `admin` | Submit incident & trigger LangGraph investigation |
| `POST` | `/api/v1/webhooks/alertmanager` | `system` | Alertmanager webhook intake with deduplication |
| `GET` | `/api/v1/incidents`, `/incidents/{id}` | `viewer`+ | List & inspect incidents |
| `GET` | `/api/v1/incidents/{id}/reports`, `/assessment`, `/memory`, `/actions` | `viewer`+ | Specialist reports, consolidated assessment, recalled memories, actions |
| `GET` | `/api/v1/incidents/{id}/correlation`, `/runbook`, `/change-impact`, `/postmortem` | `viewer`+ | Causal graph, 5-phase runbook, blast radius, blameless post-mortem |
| `POST` | `/api/v1/incidents/{id}/confirm-resolution` | `engineer`, `admin` | Confirm resolution & promote to `iir-verified` bank |
| `GET` / `POST` | `/api/v1/actions`, `/actions/{id}/evaluate` | `viewer`+ / `engineer`+ | List/inspect actions with `SNP-...` snapshots or evaluate via Supervisor |
| `GET` / `POST` | `/api/v1/approvals`, `/approvals/{id}/decision` | `engineer`+ / `security_approver`+ | Approval queue & L2/L3 cryptographic approval decisions |
| `POST` | `/api/v1/incidents/{id}/stop`, `/system/stop` | `engineer`+ / `admin` | Per-incident & global emergency stop killswitches |
| `GET` | `/api/v1/analytics/summary` | `viewer`+ | SRE MTTR, incident distributions, agent telemetry & audit status |
| `GET` | `/api/v1/audit`, `/audit/verify` | `security_approver`, `admin` | Query & verify SHA-256 audit hash chain integrity |
| `POST` / `GET` | `/api/v1/advanced/predict`, `/replay/{id}`, `/simulate`, `/agent-behavior`, `/sla-risk/{id}` | `viewer`+ / `engineer`+ | Phase 7 predictive alerts, replay, non-prod chaos sim, drift & SLA risk |
| `WS` | `/ws/incidents/{incident_id}` | Stream | Real-time incident lifecycle & recovery telemetry stream |

---

## Documentation

Detailed architectural specifications and task tracking live in [`docs/`](docs/):
- [`docs/ARCHITECTURE_AUDIT_REPORT.md`](docs/ARCHITECTURE_AUDIT_REPORT.md) — Consolidated technical specification & resolved decisions
- [`docs/SYSTEM_ARCHITECTURE.md`](docs/SYSTEM_ARCHITECTURE.md) — System design & component boundaries
- [`docs/AGENT_SPECIFICATIONS.md`](docs/AGENT_SPECIFICATIONS.md) — Orchestrator, `A01`–`A10`, and Supervisor specs
- [`docs/HINDSIGHT_MEMORY_ARCHITECTURE.md`](docs/HINDSIGHT_MEMORY_ARCHITECTURE.md) & [`docs/HINDSIGHT_INTEGRATION_GUIDE.md`](docs/HINDSIGHT_INTEGRATION_GUIDE.md) — Memory banks & SDK guide
- [`docs/SECURITY_ARCHITECTURE.md`](docs/SECURITY_ARCHITECTURE.md) & [`docs/HUMAN_APPROVAL_WORKFLOW.md`](docs/HUMAN_APPROVAL_WORKFLOW.md) — RBAC, risk policy, and approval gates
- [`docs/TASK_BREAKDOWN.md`](docs/TASK_BREAKDOWN.md) — Phase-by-phase implementation status
