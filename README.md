# Cloud Infrastructure Incident Intelligence & Autonomous Recovery System

A multi-agent platform that investigates cloud incidents, learns from past ones, and fixes them **only within strict safety controls**.

`FastAPI` · `LangGraph` · `Hindsight` · `PostgreSQL 16` · `SQLAlchemy 2.0` · `React` · `TypeScript` · `Tailwind CSS`

## Why

| Problem during an outage | What this system does |
|---|---|
| Logs, metrics, events and deploy diffs live in separate tools | 10 specialist agents investigate in parallel and merge findings into one causal chain |
| Past fixes and failed attempts are forgotten | Human-verified resolutions are stored and recalled, including what **not** to do |
| One root cause triggers hundreds of alerts | Separates root cause, propagation hops and surface symptoms |
| AI with write access is dangerous | Diagnosis cannot mutate anything; an independent Supervisor controls every change |

## How it works

```mermaid
flowchart LR
    A[Alert or manual report] --> B[Orchestrator]
    B <--> M[(Hindsight memory)]
    B --> C[Specialists A01-A10<br/>read-only]
    C --> D[Root-cause correlation]
    D --> E[Security & Recovery Supervisor]
    E --> F[Approval + snapshot]
    F --> G[Execute]
    G --> H{Verified?}
    H -- yes --> I[Resolved]
    H -- no --> J[Auto-rollback]
    I -- human confirms --> M
```

**Incident states:** `RECEIVED → CLASSIFIED → INVESTIGATING → ASSESSED → PROPOSED → AWAITING_APPROVAL → EXECUTING → VERIFYING → RESOLVED → CLOSED`, with `ROLLING_BACK`, `ESCALATED` and `HALTED` for failures and emergency stops.

### Specialist agents

| ID | Domain | ID | Domain |
|---|---|---|---|
| A01 | Server / VM | A06 | Traffic / Autoscaling |
| A02 | Network | A07 | Storage |
| A03 | Database | A08 | Security |
| A04 | Kubernetes | A09 | Cascading / Dependencies |
| A05 | Config / Deploy | A10 | Monitoring / Alerts |

### Memory

- `iir-verified`: human-confirmed resolutions only.
- `iir-investigations`: unverified AI hypotheses.
- Each incident is classified as `KNOWN`, `RELATED` or `UNKNOWN`. Live infrastructure is re-checked even for `KNOWN` ones.

## Safety model

| Level | Type of action | Control |
|---|---|---|
| 0 | Read-only diagnostics | Allowed through the tool gateway |
| 1 | Low-risk, reversible | Auto-approved in `dev` / `staging` only |
| 2 | Disruptive, reversible | `engineer`+ approval (15 min expiry) and snapshot |
| 3 | High-impact or destructive | `security_approver` / `admin`, typed resource name (10 min expiry) and snapshot |

- Agents can never lower a risk level. Unknown tools default to Level 3.
- Execution needs a single-use HMAC-SHA256 ticket bound to the approved parameters.
- Failed verification triggers automatic rollback.
- Secrets are redacted and log data is marked untrusted to limit prompt injection.
- A SHA-256 hash chain makes the audit log tamper-evident.
- Emergency stop works per incident or system-wide.

## Features

- SRE Command Center with live WebSocket updates, approval console and role switcher
- Generated runbooks and blameless post-mortems
- Blast-radius analysis and SLA risk estimates
- Predictive failure detection, incident replay and agent drift monitoring
- Fault simulation (disabled in `prod`)

## Getting started

Requires Python. Node.js is needed for the dashboard, and Docker for the full stack.

```bash
git clone https://github.com/Zoro1373/cloud-incident-intelligence.git
cd cloud-incident-intelligence
cp .env.example .env          # set DATABASE_URL=sqlite+aiosqlite:///./local_incident.db for local SQLite mode
pip install -r requirements.txt
```

Run the tests and demo (offline, using in-memory SQLite and a fake Hindsight client):

```bash
python -m pytest -v
python scripts/run_demo_scenarios.py
```

Run the full interactive stack locally (Backend + Supervisor + React Command Center):

```bash
# 1. Optional: start PostgreSQL 16, Prometheus & Grafana via Docker
docker compose up -d

# 2. Start FastAPI Backend (port 8000) & Independent Supervisor (port 8001)
uvicorn backend.main:app --reload --port 8000
uvicorn supervisor.main:app --reload --port 8001

# 3. Start React SRE Command Center (port 5173)
cd frontend && npm install && npm run dev
```

## API highlights

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/v1/incidents` | Report an incident |
| POST | `/api/v1/webhooks/alertmanager` | Ingest alerts |
| POST | `/api/v1/incidents/{id}/confirm-resolution` | Confirm and retain the fix |
| GET | `/api/v1/incidents/{id}/postmortem` | Generate a post-mortem |
| POST | `/api/v1/incidents/{id}/stop` | Stop one incident |
| POST | `/api/v1/system/stop` | Global emergency stop |
| GET | `/api/v1/analytics/summary` | SRE metrics |
| WS | `/ws/incidents/{id}` | Live incident stream |

## Project structure

```text
backend/     API, agents, memory, intelligence services
supervisor/  Risk policy, approvals, snapshots, execution, rollback
frontend/    React dashboard
sim/         Kubernetes (kind) config and fault scenarios
scripts/     Demo runner
docs/        Design documents
```

## Testing

97 tests cover memory, RBAC, audit chain, orchestration, all specialists, the Supervisor, adversarial security cases and six end-to-end demo scenarios: known database recall, unknown Kubernetes fault, cascading failure, Level 2 approval, auto-rollback and learning from a resolution.

> **Note:** Tests and demos run against simulated services. They do not show behaviour on real production infrastructure.
