"""Health check and dependency readiness API endpoints."""

from typing import Any, Dict
from fastapi import APIRouter
from backend.app.core.config import settings

router = APIRouter()


@router.get("", response_model=Dict[str, Any])
@router.get("/", response_model=Dict[str, Any])
async def health_check() -> Dict[str, Any]:
    """Basic liveness probe endpoint."""
    return {
        "status": "healthy",
        "service": "cloud-incident-intelligence-api",
        "version": settings.VERSION,
        "environment": settings.ENVIRONMENT,
    }


@router.get("/dependencies", response_model=Dict[str, Any])
async def dependencies_health_check() -> Dict[str, Any]:
    """Readiness probe checking configuration of dependencies without exposing any secrets."""
    return {
        "status": "ok",
        "service": "cloud-incident-intelligence-api",
        "database": {
            "configured": bool(settings.DATABASE_URL),
            "type": "sqlite" if "sqlite" in settings.DATABASE_URL else "postgresql",
            "audit_db_configured": bool(settings.AUDIT_DATABASE_URL),
        },
        "hindsight_configured": settings.is_hindsight_configured,
        "hindsight_sdk_installed": True,
        "llm_configured": settings.is_llm_configured,
        "supervisor_configured": settings.is_supervisor_configured,
        "llm_provider": settings.LLM_PROVIDER,
        "llm_model": settings.LLM_MODEL,
        "hindsight_bank_verified": settings.HINDSIGHT_BANK_VERIFIED,
        "hindsight_bank_investigations": settings.HINDSIGHT_BANK_INVESTIGATIONS,
        "environment": settings.ENVIRONMENT,
    }

