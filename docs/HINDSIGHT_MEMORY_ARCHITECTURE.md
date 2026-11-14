# Hindsight Memory Architecture

> Source reviewed: Hindsight Cloud docs (docs.hindsight.vectorize.io) — API Integration, Memory Banks, Retain, Recall, Reflect, Integrations. Items marked **VERIFY** are inconsistent or unclear in those pages and must be confirmed against the live API reference / SDK source before implementation.

## 1. What Hindsight provides (as documented)
- **Memory banks:** isolated containers with profile (name, background, disposition traits: skepticism, literalism, empathy).
- **Retain:** processes text, extracts memories, auto-classifies as *World Facts*, *Experience*, *Observations* (consolidated automatically in background); indexed for **TEMPR** retrieval (semantic, keyword/BM25, graph, temporal).
- **Recall:** multi-strategy search; params documented: `query`, `types`, `budget` (low/mid/high), `max_tokens`, `trace`, `query_timestamp`.
- **Reflect:** agentic reasoning over memories guided by bank mission/disposition; returns synthesized `text`, cited `based_on`, optional `response_schema` structured output; auto-includes **mental models**.
- **Mental models:** pre-computed reflections (manual, on-consolidation, or cron refresh; refreshes are billable).
- **Access:** Python SDK (`pip install hindsight-client`), TypeScript SDK, REST (`Authorization: Bearer`), MCP server, LangGraph integration; bank-scoped API keys exist.

## 2. Important constraint
Hindsight classifies memories itself; **we cannot rely on it to hold a "verified" flag**. Verification status must be enforced by *which bank* content goes into and by how content is written, with PostgreSQL as the authority on status. [RECOMMENDED]

## 3. Bank design [RECOMMENDED]
| Bank | Contents | Written by | Read by |
|------|----------|-----------|---------|
| `iir-verified` | Human-confirmed incidents: symptoms, confirmed root cause, **verified resolutions with recovery evidence**, confirmed failed actions, human feedback | Memory Service only, after `CLOSED` | ORCH, all agents (default recall target) |
| `iir-investigations` | Suspected causes, AI hypotheses, in-progress findings, unconfirmed/unresolved incidents | Memory Service on agent candidate submission | ORCH, agents (always labelled *unverified*) |
| `iir-topology` (optional, P1) | Service dependency facts, architecture notes | Engineers / A09 with approval | A09, A05, A10 |

Rationale: bank isolation gives a hard boundary between "verified" and "not verified"; recall from `iir-verified` can never return a hypothesis. Alternative (single bank + tags) is simpler but depends on tag filtering — tags appear in the UI docs, but SDK filter parameters are **VERIFY**.

Bank profile suggestion: high **skepticism** for both incident banks; background text describing the cloud-incident domain and the rule "distinguish confirmed fact from hypothesis".

## 4. Retain
**What is stored** (each as a self-contained natural-language record plus context): incident description, symptoms, diagnostic findings (with evidence refs), root cause + status, attempted solutions, **failed solutions and why**, verified resolution, recovery evidence, human feedback.
**Content template** (one retain item per incident section; Hindsight docs recommend specific, contextual natural language):
```
[INC-2026-0042][provider=aws][service=checkout-api][category=database,config]
Status: VERIFIED_RESOLVED (confirmed by j.doe 2026-11-02)
Symptoms: HTTP 503; "too many connections" in Postgres logs; pool at 100/100.
Root cause (confirmed): DB_POOL_MAX lowered to 20 in deploy 7f3a; retry storm from cart-service.
Resolution (verified): rollout undo of deploy 7f3a; connections fell below 40% within 4 min, error rate <0.5% for 15 min.
Failed attempt: restarting checkout pods — no effect (pool refilled).
```
Parameters to use: `content`, `context`, `timestamp` (ISO 8601), `async` for batches. Whether `metadata`/`tags` are accepted by the SDK: **VERIFY** (retain page shows a `metadata` example but its request-parameter table lists only items/content/context/timestamp). Until verified, the bracketed header in the content is the portable carrier of metadata, and **PostgreSQL stores the authoritative metadata**.

**Gate:** Memory Service refuses to write to `iir-verified` unless PostgreSQL shows `state=CLOSED`, `verification=PASSED`, `root_cause_status=CONFIRMED`, and a human confirmation record.

## 5. Recall
Query form: natural-language questions work best per docs ("What caused 503s with DB connection exhaustion on checkout-api and what fixed it?"). Procedure:
1. Build 2–3 queries per incident (symptom-based, entity-based, error-signature-based).
2. `recall` on `iir-verified` first, then `iir-investigations` (budget `mid`; `high` for Unknown candidates).
3. Return results to ORCH with bank origin attached → **verification label travels with every excerpt**.
4. Compute knowledge class ([INCIDENT_LIFECYCLE.md](INCIDENT_LIFECYCLE.md)).
Docs show `limit`, `min_score` and type value `world_fact` in examples that are **not** in the parameter table, and the response type value as `world` — **VERIFY**; wrap the SDK in an adapter so such details live in one file.

## 6. Reflect
Used for: recurring problems, comparing historical incidents, common root causes, evidence-backed recommendation drafts, runbook seeds. Use `context` for the current incident summary; use `response_schema` for structured output (confidence, cited items). Reflect output is **an AI synthesis → recorded as hypothesis/recommendation, never as verified fact.** Doc inconsistencies (`query` vs `question`; `based_on` vs `sources`) — **VERIFY**.
Mental models (e.g. "recurring causes of DB connection incidents") use scheduled refresh to cap cost [RECOMMENDED].

## 7. Cross-agent access
- Agents call Memory Service, not Hindsight directly; Memory Service holds the only Hindsight key (bank-scoped keys per bank where available).
- All agents may recall both incident banks; specialist-specific narrowing is done in the *query* (and tags if verified).
- Writes: agents *submit candidates* → Memory Service validates, labels, writes to `iir-investigations`.

## 8. Memory lifecycle
```mermaid
flowchart LR
  A[Agent finding] -->|candidate| B[Memory Service]
  B -->|label: hypothesis/suspected/confirmed-in-incident| C[iir-investigations]
  D[Incident CLOSED + human confirmed] --> E[Promotion job]
  E -->|retain verified record| F[iir-verified]
  C -. recalled with UNVERIFIED label .-> G[Future incidents]
  F -. recalled as VERIFIED .-> G
  H[Later contradiction / bad outcome] --> I[Correction record retained; PG status DEPRECATED]
```
Corrections: Hindsight docs reviewed do not describe deleting individual memories — treat memory as append-mostly; retain a **correction/superseding record** and mark PostgreSQL status `DEPRECATED` (deletion API **VERIFY**).

## 9. Quality & verification rules
1. Five statuses, never mixed in one record: `CONFIRMED_FACT`, `SUSPECTED_CAUSE`, `AI_HYPOTHESIS`, `FAILED_ACTION`, `VERIFIED_RESOLUTION`.
2. An untested AI recommendation is never labelled verified.
3. A resolution is verified only with recovery evidence (post-checks passed) **and** human confirmation.
4. Secrets/PII redacted before retain; logs are summarised, not dumped.
5. Staleness: recalled verified items older than TBD months or from different versions are downgraded to Related.
6. Retain failures never block incident handling (queue + retry); PostgreSQL remains complete.

## 10. Open items
Cloud vs self-hosted · tag/metadata support · memory deletion/correction API · rate limits and cost per retain (retain/refresh are metered) · data residency. See [DECISIONS_AND_ASSUMPTIONS.md](DECISIONS_AND_ASSUMPTIONS.md).
