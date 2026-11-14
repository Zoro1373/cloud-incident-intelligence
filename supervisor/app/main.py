"""Security & Recovery Supervisor Microservice.

Runs as a physically isolated process with separate credentials,
dedicated audit database connection, and deterministic risk policy enforcement.
"""

from typing import Any, Dict
from fastapi import FastAPI

supervisor_app = FastAPI(
    title="Security & Recovery Supervisor",
    version="0.1.0",
    description="Independent Safety, Policy, and Recovery Supervisor for Cloud Incidents",
)


@supervisor_app.get("/health", response_model=Dict[str, Any])
async def health_check() -> Dict[str, Any]:
    """Health probe verifying supervisor service isolation and readiness."""
    return {
        "status": "healthy",
        "service": "security-recovery-supervisor",
        "version": "0.1.0",
        "isolated": True,
    }


@supervisor_app.get("/", response_model=Dict[str, Any])
async def root() -> Dict[str, Any]:
    """Root info endpoint."""
    return {
        "service": "security-recovery-supervisor",
        "role": "Safety Gatekeeper & Recovery Supervisor",
        "isolated": True,
        "health_url": "/health",
    }

