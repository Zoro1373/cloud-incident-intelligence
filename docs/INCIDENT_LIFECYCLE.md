# Incident Lifecycle

## 1. State machine
```mermaid
stateDiagram-v2
  [*] --> RECEIVED
  RECEIVED --> CLASSIFIED
  CLASSIFIED --> INVESTIGATING
  INVESTIGATING --> ASSESSED
  ASSESSED --> PROPOSED
  PROPOSED --> AWAITING_APPROVAL: Level 2/3
  PROPOSED --> EXECUTING: Level 0/1 allowed
  AWAITING_APPROVAL --> EXECUTING: approved
  AWAITING_APPROVAL --> PROPOSED: rejected / revise
  AWAITING_APPROVAL --> ESCALATED: timeout
  EXECUTING --> VERIFYING
  EXECUTING --> ROLLING_BACK: failure / unexpected change
  ROLLING_BACK --> VERIFYING
  VERIFYING --> RESOLVED: checks pass
  VERIFYING --> INVESTIGATING: checks fail
  RESOLVED --> CLOSED: post-mortem confirmed, memory retained
  INVESTIGATING --> ESCALATED: cannot proceed
  ESCALATED --> INVESTIGATING
  ANY --> HALTED: emergency stop
```

## 2. Phases
| Phase | What happens | Exit criteria |
|-------|--------------|---------------|
| Detection | Alertmanager webhook or engineer submits report; deduplicated against open incidents | Incident record created |
| Classification | Multi-label category + severity; knowledge status computed | Categories and `knowledge_class` set |
| Investigation | Specialists run read-only diagnostics in parallel | All required reports in or timed out |
| Assessment | ORCH merges, flags conflicts, ranks causes | `ConsolidatedAssessment` stored |
| Approval | SUP classifies each action; humans approve L2/L3 | Each action decided |
| Execution | Executor runs signed tickets one step at a time; SUP monitors | Step success or rollback |
| Verification | Predefined health checks + metric thresholds over a stability window | Pass → `RESOLVED` |
| Closure | Post-mortem drafted; human confirms root-cause status; verified knowledge retained | `CLOSED` |

## 3. Knowledge classification (Known / Related / Unknown)
Computed from **several signals**, not one similarity score:
`recall_hit_count`, best relevance, **entity overlap** (service, provider, error signature, resource type), **symptom overlap**, **environment match** (version, topology), **verified-resolution present?**, **recency/staleness**, **prior failed fixes**.

| Class | Rule of thumb (thresholds TBD, calibrate on replay set) |
|-------|-----------------------------------------------------|
| Known | Strong symptom + entity + environment match **and** a verified resolution exists |
| Related | Partial match, or match without a verified resolution, or different environment |
| Unknown | Multiple retrieval signals weak across recall *and* a reflect pass finds nothing relevant |

A single low score never yields "Unknown". Unknown requires the engineer to be told explicitly that no sufficiently relevant history was found.

## 4. Path A — Historical incident found
1 Receive → 2 Classify → 3 Recall → 4 Compare symptoms/environment → 5 Judge relevance of historical resolutions (include failed fixes) → 6 Run **current** diagnostics (history never replaces checks) → 7 Recommendation → 8 Send to SUP → 9 Approval if required → 10 Execute → 11 Verify → 12 Retain verified experience.

## 5. Path B — New/unfamiliar incident
1 Receive → 2 Classify → 3 Recall/reflect → 4 Insufficient matches → 5 **Tell engineer** no relevant history → 6 Diagnostics → 7 Hypotheses + tests → 8 Evidence → 9 Troubleshooting plan → 10 Risk evaluation → 11 Approval → 12 Execute → 13 Verify → 14 Save verified results.

## 6. Closure & retention rule
Only after `RESOLVED` **and** human confirmation of root-cause status is the incident written to the verified bank. Unresolved or unconfirmed incidents go to the investigation bank as hypotheses ([HINDSIGHT_MEMORY_ARCHITECTURE.md](HINDSIGHT_MEMORY_ARCHITECTURE.md)).

Related: [HUMAN_APPROVAL_WORKFLOW.md](HUMAN_APPROVAL_WORKFLOW.md), [SNAPSHOT_AND_ROLLBACK.md](SNAPSHOT_AND_ROLLBACK.md).
