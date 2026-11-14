# Project Overview

## 1. Vision [CONFIRMED]
An intelligent multi-agent platform that identifies, investigates, categorizes and helps resolve cloud infrastructure incidents, and that gets better at it with every verified incident through Hindsight persistent memory.

> **Guiding principle:** every *verified* incident should improve the system's ability to investigate and handle future incidents.

## 2. Problem Statement
Modern cloud incidents share four pain points:
1. **Fragmented evidence.** Logs, metrics, deploy history and alerts live in different tools; engineers correlate them by hand under pressure.
2. **Lost institutional knowledge.** The fix for last quarter's connection-pool exhaustion lives in one engineer's head or a stale wiki page.
3. **Alert noise.** Dozens of alerts describe one root cause; the symptom (e.g. HTTP 503) is mistaken for the cause.
4. **Risky remediation.** Fast, manual fixes during outages cause secondary incidents; AI automation without guardrails would amplify that risk.

## 3. Objectives
| ID | Objective | Measurable target (TBD with owner) |
|----|-----------|-------------------------------------|
| O1 | Classify incoming incidents into one or more of ten domains | ≥ 90% category accuracy on the replay set |
| O2 | Reuse verified historical knowledge | Known/Related incidents cite ≥ 1 verified past resolution |
| O3 | Investigate unfamiliar incidents honestly | 0 fabricated "historical" fixes in the test corpus |
| O4 | Keep humans in control of risky changes | 100% of Level 2/3 actions have an approval record |
| O5 | Recover safely | Every executed action has a recovery point or documented "no-rollback" reason |
| O6 | Learn | Verified incidents are retained and recalled in later incidents (demonstrable in demo 6) |

## 4. Target Users
- **On-call SRE / cloud engineer** — primary; receives diagnosis and approves actions.
- **Incident commander** — reads consolidated assessment and post-mortem.
- **Security officer** — reviews Level 3 approvals, audit trail.
- **Platform lead / engineering manager** — uses analytics, recurring-problem reports.

## 5. Scope
**In scope (phase 1):** orchestration, 10 specialists (read-only diagnostics first), Supervisor, approval UI, Hindsight retain/recall/reflect, PostgreSQL records, simulated infrastructure (Docker/Kubernetes), post-mortems, recovery verification.
**Out of scope (phase 1):** autonomous Level 3 operations, multi-tenant SaaS hosting, real production cloud accounts, full advanced features (12–17 are designed for, not built).

## 6. Expected Outcomes
- Lower mean time to diagnose (MTTD-diagnosis) via parallel specialist investigation.
- Evidence-backed recommendations rather than guesses.
- A growing, auditable knowledge base of verified incidents.
- A safe path from "recommendation" to "executed and verified fix".

## 7. Related documents
[SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md) · [FEATURES.md](FEATURES.md) · [DECISIONS_AND_ASSUMPTIONS.md](DECISIONS_AND_ASSUMPTIONS.md)
