"""High-level Orchestrator service wrapping LangGraph graph execution and database persistence."""

import logging
import uuid
from typing import Any, Dict, List, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.agents.graph import OrchestratorGraph
from backend.app.agents.state import OrchestratorGraphState
from backend.app.db.models.action import ActionModel
from backend.app.db.models.incident import IncidentModel
from backend.app.db.models.report import AgentReportModel, FindingModel
from backend.app.schemas.action import compute_canonical_parameters_hash
from backend.app.schemas.report import AgentReportSchema
from backend.app.services.audit.hash_chain import AuditHashChainService
from backend.app.services.llm.adapter import LLMAdapter
from backend.app.services.memory import HindsightMemoryService
from backend.app.services.tools.gateway import ToolGateway
from supervisor.app.service import SupervisorService

logger = logging.getLogger(__name__)


class IncidentOrchestrator:
    """Orchestrates multi-agent incident investigations and synchronizes state with PostgreSQL."""

    def __init__(
        self,
        tool_gateway: Optional[ToolGateway] = None,
        memory_service: Optional[HindsightMemoryService] = None,
        llm: Optional[LLMAdapter] = None,
        audit_service: Optional[AuditHashChainService] = None,
    ) -> None:
        self.tool_gateway = tool_gateway or ToolGateway()
        self.memory_service = memory_service or HindsightMemoryService()
        self.llm = llm or LLMAdapter()
        self.audit_service = audit_service or AuditHashChainService()
        self.graph = OrchestratorGraph(
            tool_gateway=self.tool_gateway,
            memory_service=self.memory_service,
            llm=self.llm,
        )

    async def investigate_incident(
        self,
        incident_id: str,
        title: str,
        description: str,
        service: str,
        cloud_provider: str = "k8s-sim",
        environment: str = "dev",
        severity: str = "SEV3",
        symptoms: Optional[List[str]] = None,
        categories: Optional[List[str]] = None,
        db_session: Optional[AsyncSession] = None,
    ) -> OrchestratorGraphState:
        """Run the end-to-end multi-agent LangGraph investigation and persist results to DB."""
        initial_state: OrchestratorGraphState = {
            "incident_id": incident_id,
            "title": title,
            "description": description,
            "cloud_provider": cloud_provider,
            "service": service,
            "environment": environment,
            "severity": severity,
            "symptoms": symptoms or [],
            "categories": categories or [],
            "state": "RECEIVED",
            "errors": [],
        }

        final_state = await self.graph.run(initial_state)

        # If a db_session is provided, persist findings, reports, and actions
        if db_session:
            await self._persist_investigation_results(db_session, final_state)

        return final_state

    async def _persist_investigation_results(
        self, db: AsyncSession, final_state: OrchestratorGraphState
    ) -> None:
        """Save specialist reports, atomic findings, and proposed actions into PostgreSQL."""
        incident_id = final_state["incident_id"]

        # Fetch existing incident model
        stmt = select(IncidentModel).where(IncidentModel.id == incident_id)
        res = await db.execute(stmt)
        incident_model = res.scalar_one_or_none()

        if incident_model:
            incident_model.state = final_state.get("state", "ASSESSED")
            incident_model.categories = final_state.get("categories", incident_model.categories)
            incident_model.severity = final_state.get("severity", incident_model.severity)

            # Knowledge class
            k_class = final_state.get("knowledge_classification", {})
            if k_class:
                incident_model.knowledge_class = k_class.get("knowledge_class")
                incident_model.knowledge_signals = k_class

            # Root cause summary from ranked causes
            assessment = final_state.get("consolidated_assessment", {})
            ranked = assessment.get("ranked_causes", [])
            if ranked:
                incident_model.root_cause_status = "SUSPECTED"
                incident_model.root_cause_summary = ranked[0].get("statement")

        # Persist Agent Reports and Findings
        reports_data = final_state.get("agent_reports", [])
        for r_dict in reports_data:
            report_schema = AgentReportSchema(**r_dict)
            report_model = AgentReportModel(
                incident_id=incident_id,
                agent_id=report_schema.agent_id,
                schema_version=report_schema.schema_version,
                status=report_schema.status.value,
                hypotheses=[h.model_dump() for h in report_schema.hypotheses],
                could_not_verify=report_schema.could_not_verify,
                memory_candidates=report_schema.memory_candidates,
            )
            db.add(report_model)
            await db.flush()

            # Persist findings for this report
            for f in report_schema.findings:
                finding_model = FindingModel(
                    id=f.id,
                    incident_id=incident_id,
                    agent_id=f.agent_id,
                    kind=f.kind.value,
                    statement=f.statement,
                    evidence=[e.model_dump() for e in f.evidence],
                    confidence=f.confidence,
                    time_range=f.time_range,
                    disproved_by=f.disproved_by,
                )
                db.add(finding_model)

        # Persist proposed actions
        proposed_actions = final_state.get("proposed_actions", [])
        for act in proposed_actions:
            params = act.get("parameters", {})
            params_hash = compute_canonical_parameters_hash(params)
            action_id = act.get("id") or f"ACT-{uuid.uuid4().hex[:6].upper()}"
            idempotency_key = act.get("idempotency_key") or f"act-{incident_id}-{uuid.uuid4().hex[:6]}"
            recovery_mech = act.get("recovery_mechanism", "STATE_EXPORT")
            if hasattr(recovery_mech, "value"):
                recovery_mech = recovery_mech.value

            action_model = ActionModel(
                id=action_id,
                incident_id=incident_id,
                proposed_by=act.get("proposed_by", "ORCH"),
                tool=act.get("tool", "unknown"),
                parameters=params,
                target_resources=act.get("target_resources", []),
                rationale=act.get("rationale", ""),
                evidence_refs=act.get("evidence_refs", []),
                risk_level=act.get("risk_level", 2),
                idempotency_key=idempotency_key,
                recovery_mechanism=str(recovery_mech),
                status="PROPOSED",
                parameters_hash=params_hash,
            )
            db.add(action_model)
            await db.flush()

            # Automatically submit proposed action to the Supervisor for policy evaluation & approval generation
            try:
                supervisor = SupervisorService(audit_service=self.audit_service)
                await supervisor.evaluate_and_register_proposal(
                    session=db,
                    action=action_model,
                    environment=incident_model.environment if incident_model else "dev",
                )
            except Exception as exc:
                logger.warning("Supervisor evaluation skipped or failed for action %s: %s", action_id, exc)
