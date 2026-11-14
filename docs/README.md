# Documentation Index — Cloud Infrastructure Incident Intelligence & Autonomous Recovery System

**Status:** Blueprint v0.1 — awaiting owner review. No application code has been written. No integration (Hindsight, LangGraph, Kubernetes, cloud providers) has been tested.

**Conventions used in every document**
- **[CONFIRMED]** — stated by the project owner in the master prompt.
- **[RECOMMENDED]** — architect's proposal, open to change.
- **[FUTURE]** — optional, post-phase-1.
- **TBD** — not decided; listed in `DECISIONS_AND_ASSUMPTIONS.md`.
- **VERIFY** — external fact (API, version) that must be checked against vendor docs before coding.

| # | File | Purpose |
|---|------|---------|
| 1 | [PROJECT_OVERVIEW.md](PROJECT_OVERVIEW.md) | Vision, problem, objectives, users, outcomes |
| 2 | [PROBLEM_ANALYSIS.md](PROBLEM_ANALYSIS.md) | The ten incident categories with scenarios and impact |
| 3 | [FEATURES.md](FEATURES.md) | 17 selected features, priority, acceptance criteria |
| 4 | [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md) | Components, diagrams, data flow, tech decisions |
| 5 | [AGENT_SPECIFICATIONS.md](AGENT_SPECIFICATIONS.md) | Orchestrator, 10 specialists, Supervisor |
| 6 | [AGENT_COMMUNICATION.md](AGENT_COMMUNICATION.md) | Messaging, delegation, parallelism, conflicts |
| 7 | [INCIDENT_LIFECYCLE.md](INCIDENT_LIFECYCLE.md) | State machine, Path A / Path B |
| 8 | [HINDSIGHT_MEMORY_ARCHITECTURE.md](HINDSIGHT_MEMORY_ARCHITECTURE.md) | Retain/Recall/Reflect, banks, knowledge quality |
| 9 | [INCIDENT_DATA_MODEL.md](INCIDENT_DATA_MODEL.md) | Schemas (PostgreSQL + JSON) |
| 10 | [SECURITY_ARCHITECTURE.md](SECURITY_ARCHITECTURE.md) | Permissions, threats, Supervisor, isolation, secrets |
| 11 | [SNAPSHOT_AND_ROLLBACK.md](SNAPSHOT_AND_ROLLBACK.md) | Per-resource recovery mechanisms |
| 12 | [HUMAN_APPROVAL_WORKFLOW.md](HUMAN_APPROVAL_WORKFLOW.md) | Risk levels, approvals, timeouts, emergency stop |
| 13 | [TECH_STACK.md](TECH_STACK.md) | Technology choices and rationale |
| 14 | [API_SPECIFICATION.md](API_SPECIFICATION.md) | Backend REST/WebSocket contract |
| 15 | [TESTING_STRATEGY.md](TESTING_STRATEGY.md) | Test layers, failure simulation, security tests |
| 16 | [DEVELOPMENT_ROADMAP.md](DEVELOPMENT_ROADMAP.md) | Phases, milestones, completion criteria |
| 17 | [BAND_DEVELOPMENT_WORKFLOW.md](BAND_DEVELOPMENT_WORKFLOW.md) | Coordinating coding agents with Band Desktop |
| 18 | [ENVIRONMENT_SETUP.md](ENVIRONMENT_SETUP.md) | Local setup and configuration |
| 19 | [TASK_BREAKDOWN.md](TASK_BREAKDOWN.md) | Implementable tasks with Definition of Done |
| 20 | [DECISIONS_AND_ASSUMPTIONS.md](DECISIONS_AND_ASSUMPTIONS.md) | Decisions, assumptions, open questions |
| 21 | [DEMO_SCENARIOS.md](DEMO_SCENARIOS.md) | Six scripted demonstrations |

**Reading order for new developers:** 1 → 4 → 7 → 8 → 10 → 5 → 9 → 14 → 16 → 19.

**Identifier glossary (used everywhere):** `ORCH` orchestrator · `A01`–`A10` specialist agents · `SUP` Security & Recovery Supervisor · `INC-…` incident ID · `ACT-…` action ID · `APR-…` approval ID · `SNP-…` recovery point ID.
