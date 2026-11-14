# Band Development Workflow

## 1. What Band is (and is not)
Public sources describe **Band for Developers** (launched October 2026) as a desktop app plus CLI/daemon that lets multiple AI coding agents (Claude Code, Codex, GitHub Copilot, OpenCode named in launch material) share "rooms", hand off work, and escalate questions to the developer, with a view of agents, work items, owners and blockers. Details of setup, permissions and limits are **VERIFY** against Band's own docs before relying on them.
**Band is development-time coordination only.** It is *not* the application's incident memory (that is Hindsight + PostgreSQL) and never appears at runtime. [CONFIRMED]

## 2. Agent roles for building the project [RECOMMENDED]
| Role | Responsibility | Writes to |
|------|----------------|-----------|
| Lead/Integrator | Owns task board, merges, resolves conflicts | `main` via PR |
| Backend agent | FastAPI, DB, Memory Service | `backend/` |
| Agents-graph agent | LangGraph orchestration, specialist agents, tool gateway | `backend/agents/` |
| Safety agent | Supervisor, executor, snapshots, policy | `supervisor/` |
| Frontend agent | React UI | `frontend/` |
| Test/Sim agent | Tests, fault injection, simulator | `tests/`, `sim/` |
| Reviewer agent | Independent review, security checklist; **cannot approve own-lane work** | review comments |
| Human owner | Final review, decisions, secrets | everything |

## 3. Shared tasks
`TASK_BREAKDOWN.md` is the source of truth; each task ID becomes a Band work item with owner, dependencies and Definition of Done. Interfaces (Pydantic models, OpenAPI) are agreed **first** and committed as contracts; agents code to contracts, not to each other's internals.

## 4. Rules to prevent agents diverging
1. One branch per task (`feat/T-xxx`), small PRs, no direct pushes to `main`.
2. Contract changes require Lead + owner approval and a version bump.
3. Safety lane code (`supervisor/`, risk policy, audit) needs human review plus Reviewer agent.
4. No agent gets production/cloud credentials; dev uses simulator only.
5. Agents must not edit `docs/` decisions — they raise a question in the room; Lead updates `DECISIONS_AND_ASSUMPTIONS.md`.
6. Every PR: tests, lint, type check, secret scan, link to task and doc section.

## 5. Review workflow
Author agent → CI → Reviewer agent (checklist: security principles, schema compatibility, tests, docs updated) → human owner for Level-sensitive code → merge. Escalations (ambiguity, blockers) go to the human via Band's question flow.

## 6. Collaboration cadence
Start of session: Lead posts the task slate. Hand-offs: producer posts contract + sample payloads. End of session: summary of merged work and open questions appended to a dev log (not application memory).

Related: [TASK_BREAKDOWN.md](TASK_BREAKDOWN.md), [ENVIRONMENT_SETUP.md](ENVIRONMENT_SETUP.md).
