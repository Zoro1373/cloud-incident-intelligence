# Decisions and Assumptions

## 1. Confirmed decisions (from the owner's master prompt)
| ID | Decision |
|----|----------|
| C1 | Name: Cloud Infrastructure Incident Intelligence & Autonomous Recovery System |
| C2 | 1 orchestrator + 10 specialist agents + 1 independent Security & Recovery Supervisor |
| C3 | Hindsight is mandatory; Retain, Recall, Reflect all implemented |
| C4 | Human approval stays for sensitive actions; Supervisor never merged with a specialist |
| C5 | PostgreSQL holds application records; Hindsight does not replace it; Band is not incident memory |
| C6 | Two investigation paths (Known/Related vs. Unknown); three knowledge classes |
| C7 | Risk levels 0–3; read-only by default |
| C8 | 17 selected features; advanced ones designed-for, not all built in phase 1 |
| C9 | Proposed stack: Python/FastAPI, LangGraph, Hindsight, Gemini or configurable LLM, PostgreSQL, React/Tailwind, Prometheus/Grafana, Docker/K8s, Git/GitHub, Band Desktop |
| C10 | No coding until documentation reviewed |

## 2. Assumptions made (change any of these)
| ID | Assumption | Impact if wrong |
|----|-----------|-----------------|
| A1 | Phase 1 targets a **simulated** environment (Docker/kind), not real cloud production | Cloud-specific snapshot/rollback work grows |
| A2 | Kubernetes is the first real executor target; cloud provider TBD | Provider choice changes T-027 |
| A3 | Hindsight **Cloud** is the default; self-hosted/open source remains possible | Affects keys, cost, data residency |
| A4 | Two Hindsight banks (`iir-verified`, `iir-investigations`) instead of one bank + tags | Revisit if tags/filters are confirmed |
| A5 | Retention to verified bank requires human confirmation | Slower learning, higher trust |
| A6 | Supervisor is deterministic-policy-first; LLM only advisory | — |
| A7 | Single-tenant, single-organization | Multi-tenancy is a redesign |
| A8 | Level 1 actions are auto-approved by Supervisor under policy (not by agents) | Owner may prefer approval for everything initially |
| A9 | English-only UI and prompts | — |
| A10 | Team uses Band Desktop for coding-agent coordination as described in public launch material | Workflow doc adjusts |

## 3. External facts to VERIFY before coding
Hindsight: tag/metadata support in SDK · recall filter parameter names (`types` values, `limit`, `min_score`) · reflect parameter and response field names · memory deletion/correction · rate limits, cost per operation · async retain behaviour · MCP vs SDK choice · Cloud data residency. Also: LangGraph current API, Gemini model/version and quotas, Band setup and permission model, all package versions.

## 4. Open questions (essential first)
1. **Hindsight deployment:** Cloud or self-hosted? Do you already have an account/key?
2. **Deadline and team size** (determines D-phase scope; is this a hackathon demo or a long-term product?).
3. **Cloud provider** for the first real integration, or simulator only?
4. **LLM provider** confirmation (Gemini specifically?) and budget limit per incident.
5. **Auth/IdP** for humans (simple local users acceptable for phase 1?).
6. **Second approver** required for Level 3?
7. **Where to anchor audit hashes** externally (object store, git, none for phase 1)?
8. Notification channels (Slack/email/pager) in scope?

## 5. Decisions requiring owner approval
Bank design (A4) · human-confirmation gate (A5) · Level 1 auto-approval (A8) · scope of phase 1 (A1/A2) · approval timeouts (15 / 10 min defaults) · whether advanced features 12–17 get any phase-1 work.

## 6. Phase 0 CTO & Project Owner Approved Resolutions (2026-11-14)
The following 6 architectural decisions from `ARCHITECTURE_AUDIT_REPORT.md` Section 15 were formally reviewed and approved by the CTO Orchestrator and Project Owner on 2026-11-14 prior to Phase 0 Task 2 execution:

1. **Hindsight Instance Target:** Approved Hindsight Cloud (`https://api.hindsight.vectorize.io`) as default deployment with offline `FakeMemoryClient` fallback for local unit and CI tests.
2. **LLM Provider & Budget Caps:** Approved Google Gemini as default reasoning engine (`gemini-1.5-pro` for Orchestrator/Supervisor, `gemini-1.5-flash` for specialists) under configurable provider adapter.
3. **Dual-Bank Architecture Approval:** Approved dual-bank isolation strategy (`iir-verified` for human-confirmed fixes and `iir-investigations` for AI working hypotheses) with `HINDSIGHT_BANK_ID` alias for backward-compatible SDK scripts.
4. **Approval Timeout Defaults:** Approved 15-minute validity for Level 2 actions (`engineer` role) and 10-minute validity for Level 3 actions (`security_approver` role); timeouts transition strictly to `EXPIRED`, setting action status to `DENIED` and incident state to `ESCALATED` (never auto-approved).
5. **Level 1 Auto-Approval Policy:** Approved Supervisor auto-approval of Level 1 actions (stateless pod restart, DNS flush, alert silencing) in `dev` and `staging` environments under policy.
6. **Phase Nomenclature:** Approved formal adoption of the Phase 0 through Phase 8 roadmap classification across all sprint planning and task tracking.

