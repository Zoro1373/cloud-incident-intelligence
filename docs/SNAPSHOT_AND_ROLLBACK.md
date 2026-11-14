# Snapshot and Rollback

**Core idea:** "snapshot", "backup", "state export" and "rollback" are *different* mechanisms. SUP picks the mechanism per resource type, and records which one was used. Where none is reliable, that is stated, and the action is raised to a higher risk level.

## 1. Mechanism definitions
| Mechanism | What it captures | Restores | Typical use |
|-----------|------------------|----------|-------------|
| **State export** | Declarative config (YAML/JSON/Terraform state) | Config re-apply | K8s manifests, deployment specs, firewall rules, IAM policy docs |
| **Snapshot** | Point-in-time copy of a block volume / VM disk / DB instance | Resource/volume restore (data after snapshot lost) | Disks, RDS-style instances |
| **Backup** | Logical/consistent data copy (dump, PITR/WAL) | Data restore, often to new target | Databases, object stores |
| **Reverse operation** | Inverse of the action | Undo | `rollout undo`, scale back, re-enable rule |
| **None documented** | — | — | e.g. key revocation → forward-fix only; Level 3 |

## 2. Resource → mechanism map [RECOMMENDED]
| Resource | Pre-action recovery point | Rollback method | Limits |
|----------|--------------------------|-----------------|--------|
| K8s Deployment/ConfigMap | State export (+ rollout history revision) | `kubectl rollout undo` / re-apply export | In-memory pod state lost |
| K8s scale/HPA | State export | Re-apply previous values | — |
| Firewall / security group / route | State export of rule set | Re-apply previous rules | Order-sensitive rules; active connections dropped |
| IAM policy | Policy document export + version ID | Restore previous version | Propagation delay; may be Level 3 |
| VM reboot | None needed (stateless op) but disk snapshot optional | Cannot "un-reboot" | Mark as non-reversible, L2 |
| VM/volume change | Disk snapshot | Restore from snapshot | Data written after snapshot lost; time cost |
| Database config/param | Parameter export | Revert param | Some params need restart |
| Database data-affecting | Backup/PITR point + snapshot | Restore to new instance, then cut over | Long RTO; Level 3 only |
| Application deployment | Previous image digest + manifest export | Redeploy previous digest | Schema migrations are **not** auto-reversible |

## 3. Workflow
```mermaid
flowchart TD
  P[Approved action] --> C[SUP: capture recovery point]
  C --> V1{Recovery point verified?}
  V1 -- no --> X[Block; escalate to human]
  V1 -- yes --> E[Execute step]
  E --> M[Monitor: expected change only?]
  M -- unexpected/failed --> H[Halt further steps]
  H --> R[Rollback via mapped mechanism]
  R --> HV[Post-rollback health verification]
  HV -- fail --> ESC[Escalate: manual recovery runbook]
  HV -- pass --> OK[Record ROLLED_BACK]
  M -- ok --> VV[Recovery verification]
```
Rollback itself is an action with a Supervisor ticket (auto-allowed when restoring a recovery point created in this incident; human notified).

## 4. Recovery verification
Defined *before* execution per action: health endpoints, key metrics vs. baseline, error rate threshold, dependency checks, stability window (e.g. 10–15 min, TBD). Evidence (queries + results hash) stored in PostgreSQL. A rollback is verified the same way. "Recovered" is never inferred from the command's exit code.

## 5. Limitations (state honestly)
Snapshots can be crash-consistent only; restore may lose recent writes; some operations are irreversible; cloud APIs are eventually consistent; restore testing is expensive — phase 1 restores are **tested only in the simulator**, never claimed for real clouds until tested.

Related: [SECURITY_ARCHITECTURE.md](SECURITY_ARCHITECTURE.md), [TESTING_STRATEGY.md](TESTING_STRATEGY.md).
