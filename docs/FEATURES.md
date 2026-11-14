# Features

Priority: **P0** = phase 1 must-have · **P1** = phase 2 · **P2** = designed-for, built later. Source: all 17 are **[CONFIRMED]** selections; priorities are **[RECOMMENDED]**.

## Core features

| # | Feature | Description | Benefit | Priority | Acceptance criteria |
|---|---------|-------------|---------|----------|---------------------|
| 1 | Multi-agent orchestration | ORCH classifies, delegates to A01–A10 in parallel, merges reports | Faster, broader diagnosis | P0 | Given a multi-domain incident, ≥2 agents run concurrently and one consolidated assessment is produced |
| 2 | Hindsight Retain/Recall/Reflect | Memory service wrapping the three operations | Learning across incidents | P0 | Retain→Recall round-trip demonstrated against a real Hindsight bank (VERIFY API first) |
| 3 | Known / Related / Unknown detection | Multi-signal comparison, never a single score | Honest reuse vs. investigation | P0 | Labelled test set classified ≥ target accuracy; low single score alone never yields "Unknown" |
| 4 | Cross-agent knowledge sharing | All agents read shared banks; scoped writes | One agent's finding helps others | P0 | Finding retained by A03 is recalled by A09 in a later incident |
| 5 | Root-cause correlation | ORCH builds causal chain from specialist evidence | Cause vs. symptom clarity | P0 | Report lists ranked causes, supporting evidence IDs, conflicts |
| 6 | Human approval workflow | Level 2/3 actions blocked until approved | Safety, accountability | P0 | No Level ≥2 action executes without an `APPROVED` record bound to its exact parameters |
| 7 | Independent Security Supervisor | Separate service validating every action | Defence in depth | P0 | Supervisor rejects an out-of-scope action even when ORCH and agent recommend it |
| 8 | Permission management | RBAC for agents and humans; least privilege | Limits blast radius | P0 | Agent calling a tool outside its allow-list is denied and audited |
| 9 | Snapshots & rollback | Resource-specific recovery points | Reversibility | P0 (K8s/config), P1 (cloud/DB) | Failed simulated change is rolled back and health verified |
| 10 | Automatic post-mortem | Generated from PostgreSQL record + evidence | Consistent learning artifact | P1 | Draft post-mortem lists timeline, root cause status, actions, follow-ups |
| 11 | Recovery verification | Post-action health checks with evidence | No false "fixed" claims | P0 | Incident cannot reach `RESOLVED` without passing verification checks |

## Advanced features (design hooks only in phase 1)

| # | Feature | Description | Priority | Architectural hook |
|---|---------|-------------|----------|--------------------|
| 12 | Predictive failure detection | Trend/anomaly models on metrics ahead of failure | P2 | Metrics ingestion interface, `PredictedRisk` incident source |
| 13 | Intelligent runbook generation | Reflect over verified incidents → draft runbooks | P1/P2 | Verified-knowledge bank + mental models |
| 14 | Change impact analysis | Pre-change dependency/risk estimate | P2 | A05 + A09 tools, dependency graph store |
| 15 | Incident replay & failure simulation | Re-run recorded incidents on simulated infra | P1 | Immutable evidence store, simulator in Docker/K8s |
| 16 | Agent behaviour monitoring | Detect drift, anomalies in agent tool use | P2 | Structured audit/tool-call events |
| 17 | Incident analytics dashboard | MTTR, recurrence, category trends | P1 | PostgreSQL reporting views, Grafana |

## Dependencies between features
`2 → 3, 4, 13` · `6, 7, 8 → 9` · `9 → 11` · `11 → 10` · `15 → 16`. See [TASK_BREAKDOWN.md](TASK_BREAKDOWN.md).
