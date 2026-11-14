"""Main API v1 router bundling all domain routers."""

from fastapi import APIRouter
from backend.app.api.v1.endpoints import audit, health

api_router = APIRouter()

# Mount health endpoints under /health
api_router.include_router(health.router, prefix="/health", tags=["health"])

# Mount audit endpoints under /audit
api_router.include_router(audit.router, prefix="/audit", tags=["audit"])
