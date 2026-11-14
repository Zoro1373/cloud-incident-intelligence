# Demo Scenarios

All run on the simulator (kind cluster + fault scripts); each is also an acceptance test. Scenario 6 depends on scenario 1 having completed.

## 1. Known incident
**Setup:** `iir-verified` seeded with a past incident: deploy lowered `DB_POOL_MAX`; fix = rollout undo.
**Fault:** reintroduce a similar bad rollout on `checkout-api`.
**Expected:** classified `config + database`; recall returns the verified incident; knowledge class **Known**; A05/A03/A04 confirm *current* evidence (history is not trusted alone); recommendation cites the past incident **and** the failed "restart pods" attempt; approval requested; rollback-undo executed; verification passes.
**Shows:** reuse of verified knowledge, no blind trust.

## 2. New incident
**Fault:** disk fills on a stateful workload from an unrecognised log pattern (nothing similar in memory).
**Expected:** recall/reflect find nothing relevant (multiple signals weak); UI tells the engineer plainly that no sufficiently relevant history exists; A07 + A01 investigate, hypotheses listed with disproving tests; plan proposed; verification; stored as new verified knowledge after human confirmation.
**Shows:** honest Unknown path; no invented history.

## 3. Multi-agent investigation
**Fault:** bad config rollout → DB pool exhaustion → retry storm → alert flood.
**Expected:** ORCH assigns A05, A03, A09, A10, A04 in parallel; A10 collapses duplicates; A02 reports network healthy; ORCH shows a conflict (A09 timeouts vs A02) and resolves it with one discriminating check; consolidated causal chain with symptom ≠ cause.
**Shows:** parallelism, correlation, conflict handling.

## 4. Human approval
**Step:** a Level 2 `rollout undo` and a Level 3 `restore backup` proposal.
**Expected:** L2 waits for engineer; reviewer changes nothing → approve; L3 requires typed resource name and security approver; a rejected variant returns to ORCH for a lower-risk alternative; an expired approval does not execute.
**Shows:** control, hash-bound approvals, no auto-approve on timeout.

## 5. Rollback
**Fault:** approved remediation worsens health (injected: wrong target config makes pods unready).
**Expected:** SUP captures state export first; monitor detects unexpected result; halts remaining steps; rolls back; post-rollback verification passes; incident marked with `FAILED_ACTION` recorded, not "resolved".
**Shows:** safe recovery; failure knowledge captured.

## 6. Hindsight learning
**Step:** repeat scenario 1's pattern on a different service after scenario 1 was confirmed and retained.
**Expected:** recall now returns scenario 1 as verified; classification **Known**; investigation faster (fewer tool calls/time, measured); analytics shows recurrence; reflect surfaces "recurring cause: pool setting regressions".
**Shows:** the system improved because of a verified incident. A control run with the verified bank empty shows the difference.

## Demo-readiness checklist
Seed scripts · reset script for banks and DB · recorded fallback outputs if LLM/Hindsight unreachable (clearly labelled as recorded) · timing rehearsal.
