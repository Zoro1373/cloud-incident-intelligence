# Infrastructure Simulator (`sim/`)

This directory houses the local Kubernetes simulator (`kind`), sample workload manifests (`sim/workloads/`), and reproducible fault injection scenarios (`sim/faults/`) supporting the 6 demo and test scenarios specified in `docs/DEMO_SCENARIOS.md`.

## Contents
- `workloads/`: Sample microservices (`checkout-api`, `cart-service`, `postgres-db`).
- `faults/`: Reproducible bash/python fault injection scripts (DB pool saturation, memory leak, network routing blackhole, disk fill).

