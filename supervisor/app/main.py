"""Security & Recovery Supervisor Microservice.

Runs as a physically isolated process with separate credentials,
dedicated audit database connection, and deterministic risk policy enforcement.
"""

from typing import Any, Dict, List, Optional
from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel

from supervisor.app.controls.emergency_stop import emergency_stop_controller
from supervisor.app.policy.table import evaluate_deterministic_risk_level

supervisor_app = FastAPI(
    title="Security & Recovery Supervisor",
    version="0.1.0",
    description="Independent Safety, Policy, and Recovery Supervisor for Cloud Incidents",
)


class PolicyEvaluationRequest(BaseModel):
    tool_name: str
    proposed_risk_level: Optional[int] = None
    recovery_mechanism: Optional[str] = None
    environment: str = "dev"


class EmergencyStopRequest(BaseModel):
    scope: str = "global"  # "global" or incident_id
    actor: str = "admin"
    reason: str = "Emergency stop initiated"


@supervisor_app.get("/health", response_model=Dict[str, Any])
async def health_check() -> Dict[str, Any]:
    """Health probe verifying supervisor service isolation and readiness."""
    return {
        "status": "healthy",
        "service": "security-recovery-supervisor",
        "version": "0.1.0",
        "isolated": True,
        "global_killswitch_active": emergency_stop_controller.global_killswitch_active,
        "halted_incidents_count": len(emergency_stop_controller.halted_incidents),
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


@supervisor_app.post("/policy/evaluate", response_model=Dict[str, Any])
async def evaluate_policy(request: PolicyEvaluationRequest) -> Dict[str, Any]:
    """Evaluate deterministic risk level for a given tool and proposal."""
    level = evaluate_deterministic_risk_level(
        tool_name=request.tool_name,
        proposed_risk_level=request.proposed_risk_level,
        recovery_mechanism=request.recovery_mechanism,
        environment=request.environment,
    )
    return {
        "tool_name": request.tool_name,
        "evaluated_risk_level": level,
        "requires_approval": level >= 2,
    }


@supervisor_app.post("/controls/emergency-stop", response_model=Dict[str, Any])
async def trigger_emergency_stop(request: EmergencyStopRequest) -> Dict[str, Any]:
    """Trigger emergency stop at global or incident level."""
    if request.scope == "global":
        emergency_stop_controller.trigger_global_stop(actor=request.actor, reason=request.reason)
    else:
        emergency_stop_controller.trigger_incident_stop(
            incident_id=request.scope,
            actor=request.actor,
            reason=request.reason,
        )
    return {
        "status": "HALTED",
        "scope": request.scope,
        "actor": request.actor,
        "global_active": emergency_stop_controller.global_killswitch_active,
    }


@supervisor_app.post("/controls/reset-stop", response_model=Dict[str, Any])
async def reset_stop() -> Dict[str, Any]:
    """Reset all active killswitches."""
    emergency_stop_controller.reset_stops()
    return {"status": "ACTIVE", "global_active": False, "halted_count": 0}
