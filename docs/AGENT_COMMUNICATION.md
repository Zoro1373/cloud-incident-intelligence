# Agent Communication

## 1. Principles [RECOMMENDED]
- Agents never call each other directly; all traffic is **ORCH ↔ agent** over typed messages (LangGraph state + persisted message log).
- Every message carries `incident_id`, `correlation_id`, `sender`, `schema_version`, timestamp.
- Agents exchange **structured reports**, not free text. Free text allowed only in `narrative` fields.
- Everything an agent receives from logs/alerts is quoted data, never instruction.

## 2. Message types
| Type | From → To | Purpose |
|------|-----------|---------|
| `InvestigationTask` | ORCH → Ax | Start/refine investigation |
| `AgentReport` | Ax → ORCH | Findings, hypotheses, proposed actions |
| `ClarificationRequest` | Ax → ORCH | Ask for more evidence/another agent's view |
| `CrossAgentQuery` | Ax → ORCH → Ay | Relayed question (ORCH mediates, logs it) |
| `ActionProposal` | ORCH → SUP | Candidate remediation step |
| `ActionDecision` | SUP → ORCH | Allow / deny / needs approval |
| `ExecutionEvent` | EXEC/SUP → ORCH | Progress, failure, rollback |
| `VerificationResult` | ORCH → record | Recovery evidence |

## 3. Delegation & parallel investigation
```mermaid
sequenceDiagram
  participant O as ORCH
  participant M as Memory Service
  participant A3 as A03 Database
  participant A5 as A05 Config
  participant A9 as A09 Dependency
  O->>M: recall(similar incidents)
  par parallel fan-out
    O->>A3: InvestigationTask
    O->>A5: InvestigationTask
    O->>A9: InvestigationTask
  end
  A3-->>O: AgentReport
  A5-->>O: AgentReport
  A9-->>O: AgentReport
  O->>O: merge + conflict check
  O->>O: ConsolidatedAssessment
```
Rules: per-agent timeout (default 90 s, TBD); partial results accepted and flagged; max one clarification round per agent in phase 1; ORCH always includes A05 for "what changed?" unless explicitly out of scope.

## 4. Structured report essentials
Each finding: `statement`, `kind` (`CONFIRMED_FACT` | `SUSPECTED_CAUSE` | `HYPOTHESIS`), `evidence[]` (tool call IDs + excerpt hash), `confidence` 0–1, `time_range`. Hypotheses must list *what would disprove them*.

## 5. Conflict resolution
1. **Detect:** ORCH compares claims about the same resource/time (e.g. A02 "network healthy" vs A09 "timeouts to dependency").
2. **Classify:** factual contradiction vs. different layers of one causal chain.
3. **Resolve by evidence:** request the specific missing check from one agent (one extra round).
4. **If unresolved:** present both hypotheses to the engineer, ranked, with discriminating test; never silently pick one.
5. Log conflicts in the assessment (`conflicts[]`) and retain as hypotheses (not facts).

## 6. Failure handling
Agent crash → retry once → mark `unavailable` in assessment. Malformed output → schema validation failure → one repair retry → else discard and flag. Tool denied → agent must record "could not verify".

Related: [AGENT_SPECIFICATIONS.md](AGENT_SPECIFICATIONS.md), [INCIDENT_DATA_MODEL.md](INCIDENT_DATA_MODEL.md).
