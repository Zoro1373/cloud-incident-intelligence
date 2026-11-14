# Tech Stack

All versions are **VERIFY** items — pin exact versions at project start from official release pages; none were installed or tested during blueprint creation.

| Layer | Choice | Why needed | Alternatives / notes | Version |
|-------|--------|-----------|---------------------|---------|
| Language/backend | Python 3.x + FastAPI + Pydantic | Async API, typed schemas shared by agents and API | — | VERIFY |
| Agent orchestration | LangGraph | Stateful graphs, parallel fan-out, human-in-the-loop interrupts, checkpointing | Plain asyncio state machine is a fallback if LangGraph friction appears | VERIFY |
| Persistent memory | Hindsight (`hindsight-client` Python SDK) | Mandatory core tech; retain/recall/reflect | Cloud vs self-hosted TBD; a documented LangGraph integration exists (evaluate, but wrap behind own Memory Service) | VERIFY |
| LLM | Gemini by default, behind a provider-agnostic adapter | Reasoning for agents; configurable per owner | Any provider; `LLM_PROVIDER`, `LLM_MODEL` env | VERIFY |
| App database | PostgreSQL + SQLAlchemy 2 + Alembic | Transactions, audit, approvals, reporting | — | VERIFY |
| Frontend | React + Tailwind CSS (TypeScript, Vite) | Approval console, incident views, dashboard | — | VERIFY |
| Realtime | FastAPI WebSocket/SSE | Live investigation and approval events | — | — |
| Monitoring | Prometheus + Alertmanager + Grafana | Alert source, metrics tools for agents, analytics dashboards | — | VERIFY |
| Infra simulation | Docker + Kubernetes (kind or minikube) + fault-injection scripts | Safe target for failures, snapshots, rollback | Chaos tooling later (F15) | VERIFY |
| Infra integration | `kubernetes` Python client; cloud SDKs (phase 2+, read-only first) | Diagnostics and executor | Provider chosen TBD | VERIFY |
| Security | RBAC, hash-chained audit log, signed action tickets (HMAC/Ed25519), secret scanning | Governance | Vault/secret manager TBD | — |
| Testing | pytest, pytest-asyncio, Playwright (UI), Testcontainers | See [TESTING_STRATEGY.md](TESTING_STRATEGY.md) | — | VERIFY |
| Quality | ruff, mypy, pre-commit, GitHub Actions | Consistency across multiple coding agents | — | VERIFY |
| Collaboration | Git/GitHub; Band Desktop for coordinating coding agents | See [BAND_DEVELOPMENT_WORKFLOW.md](BAND_DEVELOPMENT_WORKFLOW.md) | Band is **dev tooling, not runtime memory** | VERIFY |

## Dependencies deliberately NOT added (yet)
Message broker (Redis/Kafka): in-process queues + PostgreSQL suffice for phase 1 · Vector DB: Hindsight covers retrieval · Service mesh · Terraform (consider for state exports in phase 2).

## Risk notes
LLM cost/latency per incident (budgets needed) · Hindsight metering (retain/refresh billable) · LangGraph API churn (pin + adapter).
