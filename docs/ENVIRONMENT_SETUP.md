# Environment Setup (draft — untested)

Nothing here has been executed. Commands are indicative; pin versions in D1.

## 1. Prerequisites
Python (version VERIFY), Node.js LTS, Docker, kind or minikube, kubectl, PostgreSQL (via Docker), Git, Hindsight account or self-hosted instance, LLM API key.

## 2. Repository layout [RECOMMENDED]
```
backend/    FastAPI app, orchestrator, agents, memory service, tool gateway
supervisor/ Security & Recovery Supervisor + executor
frontend/   React + Tailwind
sim/        kind config, fault-injection scenarios, sample workloads
tests/      unit, integration, security, acceptance
docs/       this blueprint
```

## 3. Environment variables (`.env`, never committed; provide `.env.example`)
| Variable | Purpose |
|----------|---------|
| `DATABASE_URL` | PostgreSQL connection (app role) |
| `AUDIT_DATABASE_URL` | Supervisor's append-only audit role |
| `HINDSIGHT_BASE_URL` | Default Cloud URL per docs: `https://api.hindsight.vectorize.io` (or self-hosted URL) |
| `HINDSIGHT_API_KEY` | Held only by Memory Service |
| `HINDSIGHT_BANK_VERIFIED`, `HINDSIGHT_BANK_INVESTIGATIONS` | Bank IDs (`iir-verified`, `iir-investigations`) |
| `LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY` | Provider-agnostic LLM config |
| `SUPERVISOR_SIGNING_KEY` | Signs action tickets (Supervisor + Executor only) |
| `JWT_SECRET` / IdP settings | Auth (TBD) |
| `KUBECONFIG_READONLY`, `KUBECONFIG_EXECUTOR` | Separate kubeconfigs, different RBAC |
| `ENVIRONMENT` | `dev`/`staging` — Level policy depends on it |

## 4. Hindsight configuration steps
1. Create account/API key (bank-scoped keys recommended per docs for integrations).
2. Create banks `iir-verified` and `iir-investigations`; set background text and high skepticism.
3. Run the **API verification spike** (D0): retain/recall/reflect with the SDK, confirm metadata/tag support, parameter names, async behaviour, deletion/correction options, rate limits.
4. Record results in `DECISIONS_AND_ASSUMPTIONS.md`.

## 5. Database
Start PostgreSQL container → create roles (`app`, `audit_writer` INSERT-only, `readonly`) → run Alembic migrations → verify audit hash-chain test.

## 6. Run (target commands, VERIFY when code exists)
```
docker compose up -d postgres prometheus grafana
kind create cluster --config sim/kind.yaml
uvicorn backend.main:app --reload          # API
python -m supervisor.main                  # Supervisor
cd frontend && npm install && npm run dev  # UI
```

## 7. Safety defaults for developers
Simulator cluster only; `ENVIRONMENT=dev`; executor kubeconfig absent until D4; no real cloud credentials on dev machines or in coding-agent sessions.
