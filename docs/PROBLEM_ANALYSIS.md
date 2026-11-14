# Problem Analysis

Ten infrastructure problem categories map 1:1 to specialist agents A01–A10. Incidents frequently span several categories; the orchestrator may assign multiple agents.

| # | Category | Agent | Real-world scenario | Typical symptoms | Business impact |
|---|----------|-------|---------------------|------------------|-----------------|
| 1 | Server / VM failure | A01 | Host kernel panic after memory ECC errors; VM stuck in `stopped` after hypervisor patch | Instance status checks failing, SSH timeout, `dmesg` MCE errors, sudden CPU steal | Single-node outage, capacity loss |
| 2 | Network connectivity | A02 | Misconfigured route table after VPC peering change; DNS TTL/record error | `NXDOMAIN`, packet loss > 2%, asymmetric reachability, TCP resets | Partial or regional unreachability |
| 3 | Database | A03 | Connection pool exhausted by a leaking service; replica lag after bulk write | `too many connections`, p99 query latency up, deadlock logs, replica lag seconds↑ | Write failures, stale reads, cascading timeouts |
| 4 | Kubernetes / container | A04 | `CrashLoopBackOff` after bad image; `ImagePullBackOff` from expired registry secret; pods `Pending` for lack of resources | Restart count rising, `OOMKilled`, unschedulable events | Degraded or failed deployments |
| 5 | Configuration & deployment | A05 | New IAM policy removes S3 access; faulty rollout with wrong env var; firewall rule blocks port | Errors start right after a change event; `AccessDenied`; config drift | Self-inflicted outage — most common root cause |
| 6 | Traffic & resource | A06 | Marketing spike 10× normal RPS; autoscaler capped by quota; API throttling (429) | CPU/memory saturation, queue depth↑, 429s, HPA at max | Latency, partial failure |
| 7 | Storage | A07 | Disk 100% from runaway logs; failed nightly backup; volume detach | `No space left on device`, read-only filesystem, backup job failures | Data unavailability, data-loss risk |
| 8 | Security | A08 | Volumetric DDoS; leaked access key used from unusual region; brute-force on SSH | Request flood from many IPs, impossible-travel logins, new IAM keys | Breach, outage, compliance exposure |
| 9 | Cascading failure / dependency | A09 | Auth service slow → all callers hit timeout → retries amplify load (retry storm) | Many services failing at once, one upstream slow, timeouts then 5xx | Platform-wide outage from one small fault |
| 10 | Monitoring & alert correlation | A10 | 300 alerts for one DB fault; monitoring agent down so *no* alerts fire | Duplicate/flapping alerts, metric gaps, silence during outage | Alert fatigue, delayed response |

## Cross-category example (multi-agent)
*Symptom:* checkout API returns 503. *Evidence:* DB connections at max (A03), a deploy 12 min earlier changed pool size env var (A05), retry storm from cart service (A09), 140 duplicate alerts (A10). *Root cause (hypothesis to verify):* the deploy set `DB_POOL_MAX` too low; retries amplified. The orchestrator must reconcile these into **one** causal chain.

## Design implications
- Classification must allow **multi-label** output with confidence.
- A05 (changes) should be consulted on almost every incident — "what changed?" is the highest-yield question.
- A09 and A10 act as correlation/consolidation agents, not just domain investigators.
- Logs and alert text are untrusted input (prompt-injection risk) — see [SECURITY_ARCHITECTURE.md](SECURITY_ARCHITECTURE.md).
