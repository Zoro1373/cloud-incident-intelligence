#!/usr/bin/env bash
set -euo pipefail

# Scenario 1 & 4 Fault Injection: Bad ConfigMap rollout lowering DB_POOL_MAX on checkout-api
NAMESPACE="${SIM_NAMESPACE:-staging}"
DEPLOYMENT="${SIM_DEPLOYMENT:-checkout-api}"

echo "[sim] Injecting bad rollout fault on ${NAMESPACE}/${DEPLOYMENT} (DB_POOL_MAX=20)..."
if command -v kubectl >/dev/null 2>&1 && kubectl cluster-info >/dev/null 2>&1; then
  kubectl -n "${NAMESPACE}" set env "deployment/${DEPLOYMENT}" DB_POOL_MAX=20 --record || true
  kubectl -n "${NAMESPACE}" annotate "deployment/${DEPLOYMENT}" sim.fault="db_pool_exhaustion" --overwrite || true
else
  echo "[sim] Local dry-run mode: simulated DB_POOL_MAX=20 config regression (revision 7f3a) on ${DEPLOYMENT}"
fi
