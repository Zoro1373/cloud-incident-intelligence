# Human Approval Workflow

## 1. Risk levels and who approves
| Level | Approval | Approver role |
|-------|----------|---------------|
| 0 | None | — |
| 1 | None (Supervisor auto-approves under policy; engineer notified) | — |
| 2 | Required | `engineer` |
| 3 | Required + extra safeguards | `security_approver` (+ second approver TBD) |

## 2. Approval request contents
What will run (tool, exact parameters, targets) · why (evidence links) · knowledge class and historical outcome · risk level and reasoning · blast radius · recovery point and rollback plan · verification checks · expiry time. UI shows a diff where possible.

## 3. Process
```mermaid
sequenceDiagram
  participant SUP
  participant UI as Approval UI
  participant H as Human
  participant EX as Executor
  SUP->>UI: ApprovalRequest (hash H1)
  UI->>H: Review
  H->>UI: Approve / Reject (+comment)
  UI->>SUP: Decision (user, time)
  SUP->>SUP: re-validate; hash == H1? recovery point ready?
  SUP->>EX: signed single-use ActionTicket
```
Level 3 extras: typed confirmation of target resource name, mandatory comment, re-check at execution time, rollback plan must be marked tested.

## 4. Rejection
Reason required. Action → `REJECTED`; ORCH asked to revise plan (alternative lower-risk path or more diagnostics). Rejected proposals and reasons are stored and, once the incident closes, retained as human feedback.

## 5. Timeouts
Default approval validity: L2 = 15 min, L3 = 10 min (TBD). On expiry → `EXPIRED`; incident `ESCALATED` to next on-call; **never auto-approve on timeout**. Executing an approval after parameters or target state changed requires re-approval.

## 6. Emergency stop
Global and per-incident **STOP** in UI/API: Supervisor revokes outstanding tickets, halts the executor, freezes new proposals, notifies on-call, and offers rollback of the in-flight step. Stop is itself audited. Resuming requires an `admin`/`engineer` action with a comment.

## 7. Notifications
UI + WebSocket in phase 1; Slack/email/pager TBD.

## 8. Acceptance criteria
No L≥2 execution without matching approval · approver ≠ proposing system · expired/rejected approvals unusable · emergency stop halts a running simulated action within a bounded time (target TBD).

Related: [SECURITY_ARCHITECTURE.md](SECURITY_ARCHITECTURE.md), [API_SPECIFICATION.md](API_SPECIFICATION.md).
