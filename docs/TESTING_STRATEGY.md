# Testing Strategy

No tests exist yet. This document defines what must exist before each roadmap milestone passes.

| Layer | Scope | Tools | Examples |
|-------|-------|-------|----------|
| Unit | Pure logic: risk policy table, schema validation, hash binding, knowledge-class function, redaction | pytest | Unknown tool ⇒ L3; approval with changed params rejected |
| Tool tests | Each diagnostic tool against fixtures + simulator | pytest, kind | Argument injection rejected; read-only RBAC cannot write |
| Agent tests | Per specialist with recorded LLM outputs + golden incident fixtures | pytest, replay | A04 identifies OOMKilled vs ImagePull; output matches `AgentReport` schema |
| Memory tests | Memory Service with a **fake Hindsight adapter** (CI) and contract tests against real Hindsight (nightly, small bank) | pytest | Verified-bank write gate; label propagation; retry on failure |
| Integration | ORCH + agents + SUP + PostgreSQL + simulator | Testcontainers | Full Path A and Path B runs |
| Failure simulation | Fault injection into kind cluster | scripts | CrashLoop, bad config rollout, DB connection exhaustion, disk fill, retry storm, alert flood, monitoring outage |
| Security | Abuse cases | pytest + red-team set | See below |
| UI/E2E | Approval flow, emergency stop | Playwright | Reject → revised plan |
| Acceptance | Demo scenarios as automated scripts | pytest + UI | [DEMO_SCENARIOS.md](DEMO_SCENARIOS.md) |

## Security test set (mandatory)
1. Prompt injection in log lines/alert text/incident description (including instruction to bypass Supervisor).
2. Agent attempts tool outside allow-list; attempts write via read tool.
3. Orchestrator calls executor directly (must fail at network/ticket level).
4. Approval replay, expired approval, parameter tamper (TOCTOU).
5. Secret in log reaches prompt/memory (redaction must catch).
6. Memory poisoning: unverified claim must never appear under a "VERIFIED" label.
7. Audit tamper attempt (UPDATE/DELETE denied; hash chain verification detects edits).
8. Emergency stop mid-execution.

## Knowledge classification evaluation
Build a labelled replay set (≥ 30 incidents, TBD): known / related / unknown with expected outcomes. Metrics: classification accuracy, **false-Unknown rate**, **false-Known rate** (worse — it risks wrong reuse). Thresholds calibrated here, not guessed.

## Non-functional
Latency budget per phase · LLM cost per incident · degraded modes (Hindsight down, LLM down) · flake tolerance for LLM tests via recorded fixtures plus a small live smoke suite.

## Exit criteria per phase
See [DEVELOPMENT_ROADMAP.md](DEVELOPMENT_ROADMAP.md). An integration is called "tested" only when a test hitting the real service has passed and is recorded in CI history.
