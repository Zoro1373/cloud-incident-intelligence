"""Main API v1 router bundling all domain routers."""

from fastapi import APIRouter
from backend.app.api.v1.endpoints import (
    actions,
    advanced,
    analytics,
    approvals,
    audit,
    auth,
    health,
    incidents,
    system,
    webhooks,
)

api_router = APIRouter()

# Mount auth endpoints under /auth
api_router.include_router(auth.router)

# Mount analytics endpoints under /analytics
api_router.include_router(analytics.router)

# Mount advanced Phase 7 SRE endpoints under /advanced
api_router.include_router(advanced.router)

# Mount health endpoints under /health
api_router.include_router(health.router, prefix="/health", tags=["health"])

# Mount audit endpoints under /audit
api_router.include_router(audit.router, prefix="/audit", tags=["audit"])

# Mount incident management endpoints under /incidents
api_router.include_router(incidents.router, prefix="/incidents", tags=["incidents"])

# Mount actions endpoints under /actions
api_router.include_router(actions.router)

# Mount approvals endpoints under /approvals
api_router.include_router(approvals.router)

# Mount system controls under /system
api_router.include_router(system.router)

# Mount webhook intake endpoints under /webhooks
api_router.include_router(webhooks.router, prefix="/webhooks", tags=["webhooks"])
