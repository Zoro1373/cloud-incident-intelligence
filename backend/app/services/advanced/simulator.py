"""Safe Failure Simulation & Chaos Fault Injection Engine (Spec T-016 / Feature F15).

Executes deterministic fault simulations in non-production environments and triggers
the multi-agent LangGraph Orchestrator pipeline without touching production infrastructure.
"""

from typing import Any, Dict, List
import uuid
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.agents.orchestrator import IncidentOrchestrator
from backend.app.core.config import settings
from backend.app.db.models.incident import IncidentModel
from backend.app.schemas.advanced import FailureSimulationRequest, FailureSimulationResponse
from backend.app.services.audit.hash_chain import AuditHashChainService
from backend.app.services.memory.client import HindsightMemoryService


class ProductionSimulationBlockedError(Exception):
    """Raised when fault simulation is attempted in a production environment."""


FAULT_SCENARIOS: Dict[str, Dict[str, Any]] = {
    "db_pool_exhaustion": {
        "title": "[SIM] PostgreSQL Connection Pool Exhaustion on checkout-api",
        "description": "Simulated ConfigMap rollout revision 7f3a lowering DB_POOL_MAX from 100 to 20.",
        "service": "checkout-api",
        "cloud_provider": "k8s-sim",
        "severity": "SEV2",
        "categories": ["database", "config"],
        "symptoms": [
            "HTTP 503 Service Unavailable on /checkout endpoint",
            "FATAL: remaining connection slots are reserved for non-replication superuser connections",
            "Connection pool saturation reached 100/100 connections",
        ],
    },
    "k8s_oom_crashloop": {
        "title": "[SIM] Kubernetes CrashLoopBackOff & OOMKilled on payment-service",
        "description": "Simulated memory limit regression causing container Exit Code 137.",
        "service": "payment-service",
        "cloud_provider": "k8s-sim",
        "severity": "SEV2",
        "categories": ["kubernetes"],
        "symptoms": ["Pod status CrashLoopBackOff", "Container terminated with Exit Code 137 (OOMKilled)"],
    },
    "cascading_retry_storm": {
        "title": "[SIM] Cascading Retry Storm & HPA Saturation across checkout-api",
        "description": "Simulated synchronous retry amplification (5.0x) and HPA maxReplicas ceiling.",
        "service": "checkout-api",
        "cloud_provider": "k8s-sim",
        "severity": "SEV1",
        "categories": ["database", "cascading", "traffic"],
        "symptoms": [
            "Retry amplification factor 5.0x detected in distributed traces",
            "HPA current=10 max=10 CPU utilization 94%",
            "HTTP 503 rate elevated > 15%",
        ],
    },
    "dns_route_blackhole": {
        "title": "[SIM] CoreDNS SERVFAIL & VPC Route Blackhole on payment-gateway",
        "description": "Simulated blackhole CIDR route and CoreDNS resolution timeout.",
        "service": "payment-gateway",
        "cloud_provider": "k8s-sim",
        "severity": "SEV2",
        "categories": ["network"],
        "symptoms": ["CoreDNS SERVFAIL", "VPC route table 0.0.0.0/0 -> blackhole"],
    },
    "disk_exhaustion": {
        "title": "[SIM] Persistent Volume Disk Saturation & I/O Errors on postgres-db",
        "description": "Simulated WAL log growth filling /var/lib/postgresql/data to 98.4%.",
        "service": "postgres-db",
        "cloud_provider": "k8s-sim",
        "severity": "SEV2",
        "categories": ["storage", "database"],
        "symptoms": ["PVC mount usage 98.4%", "blk_update_request I/O error on nvme0n1"],
    },
    "failed_remediation_regression": {
        "title": "[SIM] Post-Change Regression Requiring Automated Rollback on checkout-api",
        "description": "Simulated faulty config remediation inducing pod readiness failure.",
        "service": "checkout-api",
        "cloud_provider": "k8s-sim",
        "severity": "SEV2",
        "categories": ["config", "kubernetes"],
        "symptoms": ["Readiness probe failed after config rollout", "HTTP 502/503 regression spike"],
    },
}


class FailureSimulator:
    """Injects controlled faults in non-production environments and triggers ORCH investigation."""

    @staticmethod
    async def _next_incident_id(db: AsyncSession) -> str:
        res = await db.execute(select(func.count()).select_from(IncidentModel))
        count = res.scalar_one() or 0
        candidate = f"INC-2026-{(count + 1):04d}"
        while True:
            existing = await db.execute(select(IncidentModel.id).where(IncidentModel.id == candidate))
            if not existing.scalar_one_or_none():
                return candidate
            count += 1
            candidate = f"INC-2026-{(count + 1):04d}"

    async def run_simulation(
        self,
        session: AsyncSession,
        request: FailureSimulationRequest,
        actor: str,
        memory_service: HindsightMemoryService,
    ) -> FailureSimulationResponse:
        """Validate non-prod safety guard, inject fault, and optionally trigger orchestrator."""
        if settings.ENVIRONMENT.lower() == "prod" or request.environment.lower() == "prod":
            raise ProductionSimulationBlockedError(
                "Failure simulation is strictly forbidden in production environments."
            )

        profile = FAULT_SCENARIOS[request.scenario_key]
        simulation_id = f"SIM-{uuid.uuid4().hex[:8].upper()}"

        if not request.trigger_incident:
            await AuditHashChainService.append_record(
                session=session,
                actor=actor,
                event_type="FAILURE_SIMULATION_DRY_RUN",
                payload={"simulation_id": simulation_id, "scenario_key": request.scenario_key},
            )
            await session.flush()
            return FailureSimulationResponse(
                simulation_id=simulation_id,
                scenario_key=request.scenario_key,
                injected_fault_summary=profile["description"],
                created_incident_id=None,
                incident_state=None,
                knowledge_class=None,
                assigned_agents=[],
            )

        incident_id = await self._next_incident_id(session)
        incident = IncidentModel(
            id=incident_id,
            source="ALERT",
            title=profile["title"],
            description=profile["description"],
            cloud_provider=profile["cloud_provider"],
            service=profile["service"],
            environment=request.environment,
            categories=profile["categories"],
            severity=profile["severity"],
            state="RECEIVED",
            symptoms=profile["symptoms"],
            root_cause_status="UNKNOWN",
            verification_status="NOT_RUN",
        )
        session.add(incident)
        await session.flush()

        await AuditHashChainService.append_record(
            session=session,
            actor=actor,
            event_type="FAILURE_SIMULATION_INJECTED",
            incident_id=incident_id,
            payload={
                "simulation_id": simulation_id,
                "scenario_key": request.scenario_key,
                "environment": request.environment,
            },
        )

        orchestrator = IncidentOrchestrator(memory_service=memory_service)
        final_state = await orchestrator.investigate_incident(
            incident_id=incident_id,
            title=profile["title"],
            description=profile["description"],
            service=profile["service"],
            cloud_provider=profile["cloud_provider"],
            environment=request.environment,
            severity=profile["severity"],
            symptoms=profile["symptoms"],
            categories=profile["categories"],
            db_session=session,
        )

        await session.commit()
        await session.refresh(incident)

        assigned_agents: List[str] = list(final_state.get("assigned_agents", []))
        kc = final_state.get("knowledge_classification", {}).get("knowledge_class")

        return FailureSimulationResponse(
            simulation_id=simulation_id,
            scenario_key=request.scenario_key,
            injected_fault_summary=profile["description"],
            created_incident_id=incident.id,
            incident_state=incident.state.value if hasattr(incident.state, "value") else str(incident.state),
            knowledge_class=kc,
            assigned_agents=assigned_agents,
        )


failure_simulator = FailureSimulator()
