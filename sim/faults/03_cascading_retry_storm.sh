#!/usr/bin/env bash
set -euo pipefail

# Scenario 3 Fault Injection: Cascading retry storm between cart-service and checkout-api
NAMESPACE="${SIM_NAMESPACE:-staging}"

echo "[sim] Injecting cascading retry storm (MAX_RETRIES=5, RETRY_BACKOFF_MS=0, CIRCUIT_BREAKER=DISABLED)..."
if command -v kubectl >/dev/null 2>&1 && kubectl cluster-info >/dev/null 2>&1; then
  kubectl -n "${NAMESPACE}" set env deployment/cart-service MAX_RETRIES=5 RETRY_BACKOFF_MS=0 CIRCUIT_BREAKER=DISABLED || true
  kubectl -n "${NAMESPACE}" annotate deployment/cart-service sim.fault="cascading_retry_storm" --overwrite || true
else
  echo "[sim] Local dry-run mode: simulated synchronous retry amplification storm on cart-service -> checkout-api -> postgres-db"
fi
