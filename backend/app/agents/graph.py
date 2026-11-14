"""LangGraph Multi-Agent Incident Orchestrator Graph definition."""

import asyncio
import logging
from typing import Any, Dict, List, Optional

from langgraph.graph import END, StateGraph

from backend.app.agents.specialists.base import SPECIALIST_REGISTRY, BaseSpecialistAgent
from backend.app.agents.state import OrchestratorGraphState
from backend.app.schemas.incident import ConsolidatedAssessment
from backend.app.schemas.report import (
    AgentReportSchema,
    FindingKind,
    InvestigationTaskSchema,
    ReportStatus,
)
from backend.app.services.llm.adapter import LLMAdapter
from backend.app.services.memory import HindsightMemoryService, KnowledgeClassifier
from backend.app.services.tools.gateway import ToolGateway

logger = logging.getLogger(__name__)

# Mapping from detected problem domains to specialist agent IDs
CATEGORY_TO_AGENT_MAP: Dict[str, str] = {
    "server": "A01",
    "vm": "A01",
    "host": "A01",
    "os": "A01",
    "network": "A02",
    "dns": "A02",
    "vpc": "A02",
    "database": "A03",
    "postgres": "A03",
    "rds": "A03",
    "kubernetes": "A04",
    "container": "A04",
    "k8s": "A04",
    "pod": "A04",
    "config": "A05",
    "deployment": "A05",
    "release": "A05",
    "traffic": "A06",
    "resource": "A06",
    "load": "A06",
    "autoscaling": "A06",
    "storage": "A07",
    "disk": "A07",
    "volume": "A07",
    "pvc": "A07",
    "security": "A08",
    "iam": "A08",
    "auth": "A08",
    "waf": "A08",
    "ddos": "A08",
    "cascading": "A09",
    "dependency": "A09",
    "topology": "A09",
    "trace": "A09",
    "retry": "A09",
    "monitoring": "A10",
    "alert": "A10",
    "prometheus": "A10",
    "alertmanager": "A10",
}


class OrchestratorGraph:
    """Stateful LangGraph Orchestrator managing end-to-end incident investigations."""

    def __init__(
        self,
        tool_gateway: Optional[ToolGateway] = None,
        memory_service: Optional[HindsightMemoryService] = None,
        llm: Optional[LLMAdapter] = None,
        knowledge_classifier: Optional[KnowledgeClassifier] = None,
        specialists: Optional[Dict[str, BaseSpecialistAgent]] = None,
    ) -> None:
        self.tool_gateway = tool_gateway or ToolGateway()
        self.memory_service = memory_service or HindsightMemoryService()
        self.llm = llm or LLMAdapter()
        self.knowledge_classifier = knowledge_classifier or KnowledgeClassifier()
        self.specialists = specialists or dict(SPECIALIST_REGISTRY)

        # Build and compile graph
        self.graph = self._build_graph()

    def _build_graph(self):
        workflow = StateGraph(OrchestratorGraphState)

        workflow.add_node("classify_incident", self._classify_incident_node)
        workflow.add_node("recall_and_classify_knowledge", self._recall_and_classify_knowledge_node)
        workflow.add_node("route_specialists", self._route_specialists_node)
        workflow.add_node("execute_specialists", self._execute_specialists_node)
        workflow.add_node("synthesize_assessment", self._synthesize_assessment_node)

        workflow.set_entry_point("classify_incident")
        workflow.add_edge("classify_incident", "recall_and_classify_knowledge")
        workflow.add_edge("recall_and_classify_knowledge", "route_specialists")
        workflow.add_edge("route_specialists", "execute_specialists")
        workflow.add_edge("execute_specialists", "synthesize_assessment")
        workflow.add_edge("synthesize_assessment", END)

        return workflow.compile()

    async def run(self, initial_state: OrchestratorGraphState) -> OrchestratorGraphState:
        """Execute the LangGraph orchestrator workflow on an incident."""
        return await self.graph.ainvoke(initial_state)

    async def _classify_incident_node(self, state: OrchestratorGraphState) -> Dict[str, Any]:
        """Node 1: Infer multi-label domain categories and severity from title, description, and symptoms."""
        title = state.get("title", "")
        description = state.get("description", "")
        symptoms = state.get("symptoms", [])
        existing_categories = state.get("categories", [])
        existing_severity = state.get("severity", "")

        inferred_categories, inferred_severity = self.llm.classify_incident(
            title=title, description=description, symptoms=symptoms
        )

        categories = existing_categories if existing_categories else inferred_categories
        severity = existing_severity if existing_severity else inferred_severity

        return {
            "categories": categories,
            "severity": severity,
            "state": "CLASSIFIED",
        }

    async def _recall_and_classify_knowledge_node(self, state: OrchestratorGraphState) -> Dict[str, Any]:
        """Node 2: Query Hindsight memory banks and classify incident as KNOWN, RELATED, or UNKNOWN."""
        service = state.get("service", "")
        title = state.get("title", "")
        symptoms = state.get("symptoms", [])
        categories = state.get("categories", [])
        category_str = categories[0] if categories else ""

        query = f"{service} {' '.join(symptoms)} {title}".strip()

        try:
            recall_resp = await self.memory_service.recall_similar_incidents(
                query=query,
                requesting_agent="ORCH",
                top_k=5,
            )
            recalled_items = [item.model_dump() for item in recall_resp.items]
        except Exception as exc:
            logger.warning("Memory recall failed in Orchestrator (%s), proceeding empty", exc)
            recall_resp = None
            recalled_items = []

        if recall_resp:
            classification = self.knowledge_classifier.classify_incident(
                title=title,
                service=service,
                category=category_str,
                symptoms=symptoms,
                recalled=recall_resp,
            )
            classification_dict = classification.model_dump()
        else:
            classification_dict = {
                "knowledge_class": "UNKNOWN",
                "confidence": 0.5,
                "reasoning": "Memory recall unavailable",
                "service_match": False,
                "has_verified_resolution": False,
            }

        return {
            "recalled_memories": recalled_items,
            "knowledge_classification": classification_dict,
        }

    async def _route_specialists_node(self, state: OrchestratorGraphState) -> Dict[str, Any]:
        """Node 3: Map domain categories to specialist agent IDs and prepare investigation tasks."""
        categories = state.get("categories", [])
        incident_id = state.get("incident_id", "")
        service = state.get("service", "")
        recalled = state.get("recalled_memories", [])

        assigned_agents: List[str] = []
        for cat in categories:
            cat_lower = cat.lower()
            if cat_lower in CATEGORY_TO_AGENT_MAP:
                assigned_agents.append(CATEGORY_TO_AGENT_MAP[cat_lower])

        # Deduplicate assigned agents
        assigned_agents = list(dict.fromkeys(assigned_agents))

        # Default fallback if no specialist mapped
        if not assigned_agents:
            assigned_agents = ["A03", "A05"]

        tasks: List[Dict[str, Any]] = []
        for agent_id in assigned_agents:
            task = InvestigationTaskSchema(
                incident_id=incident_id,
                category_hints=categories,
                affected_resources=[service],
                recalled_context=recalled,
            )
            tasks.append(task.model_dump())

        return {
            "assigned_agents": assigned_agents,
            "investigation_tasks": tasks,
            "state": "INVESTIGATING",
        }

    async def _execute_specialists_node(self, state: OrchestratorGraphState) -> Dict[str, Any]:
        """Node 4: Execute assigned specialists concurrently with per-agent fault isolation."""
        assigned_agents = state.get("assigned_agents", [])
        tasks_data = state.get("investigation_tasks", [])
        incident_id = state.get("incident_id", "")
        errors: List[str] = list(state.get("errors", []))

        # Build task mapping by index or ID
        async def run_single_specialist(agent_id: str, task_dict: Dict[str, Any]) -> AgentReportSchema:
            task = InvestigationTaskSchema(**task_dict)
            agent = self.specialists.get(agent_id)
            if not agent:
                raise ValueError(f"Specialist '{agent_id}' not found in registry")
            return await agent.investigate(
                task=task,
                tool_gateway=self.tool_gateway,
                memory_service=self.memory_service,
                llm=self.llm,
            )

        coros = []
        for i, agent_id in enumerate(assigned_agents):
            task_dict = tasks_data[i] if i < len(tasks_data) else tasks_data[0]
            coros.append(run_single_specialist(agent_id, task_dict))

        results = await asyncio.gather(*coros, return_exceptions=True)

        reports: List[Dict[str, Any]] = []
        for agent_id, res in zip(assigned_agents, results):
            if isinstance(res, Exception):
                logger.error("Specialist %s execution failed: %s", agent_id, res)
                errors.append(f"Specialist {agent_id} failed: {str(res)}")
                failed_report = AgentReportSchema(
                    incident_id=incident_id,
                    agent_id=agent_id,
                    status=ReportStatus.FAILED,
                    findings=[],
                    hypotheses=[],
                    could_not_verify=[f"Execution exception: {str(res)}"],
                )
                reports.append(failed_report.model_dump())
            else:
                reports.append(res.model_dump())

        return {
            "agent_reports": reports,
            "errors": errors,
        }

    async def _synthesize_assessment_node(self, state: OrchestratorGraphState) -> Dict[str, Any]:
        """Node 5: Merge specialist reports, prioritize confirmed facts over hypotheses, detect conflicts."""
        incident_id = state.get("incident_id", "")
        reports_data = state.get("agent_reports", [])
        recalled_memories = state.get("recalled_memories", [])

        confirmed_facts = []
        hypotheses = []
        proposed_actions = []

        for r_dict in reports_data:
            report = AgentReportSchema(**r_dict)
            for f in report.findings:
                if f.kind == FindingKind.CONFIRMED_FACT:
                    confirmed_facts.append(f)
            for h in report.hypotheses:
                hypotheses.append(h)
            for act in report.proposed_actions:
                proposed_actions.append(act)

        # Ranked causes: confirmed facts first, then hypotheses
        ranked_causes: List[Dict[str, Any]] = []
        for fact in confirmed_facts:
            ranked_causes.append({
                "statement": fact.statement,
                "confidence": fact.confidence,
                "kind": fact.kind.value,
                "agent_id": fact.agent_id,
                "evidence_count": len(fact.evidence),
            })

        for hyp in sorted(hypotheses, key=lambda x: x.confidence, reverse=True):
            ranked_causes.append({
                "statement": hyp.statement,
                "confidence": hyp.confidence,
                "kind": "AI_HYPOTHESIS",
                "would_be_disproved_by": hyp.would_be_disproved_by,
            })

        # Conflict check
        conflicts: List[Dict[str, Any]] = []
        # If any agent reports contradictory claims
        statements = [c["statement"] for c in ranked_causes]
        for i in range(len(statements)):
            for j in range(i + 1, len(statements)):
                s1, s2 = statements[i].lower(), statements[j].lower()
                if ("healthy" in s1 and "failure" in s2) or ("normal" in s1 and "exhausted" in s2):
                    conflicts.append({
                        "statement_a": statements[i],
                        "statement_b": statements[j],
                        "status": "UNRESOLVED_CONTRADICTION",
                    })

        assessment = ConsolidatedAssessment(
            incident_id=incident_id,
            ranked_causes=ranked_causes,
            conflicts=conflicts,
            remediation_plan=proposed_actions,
        )

        next_state = "PROPOSED" if proposed_actions else "ASSESSED"

        return {
            "consolidated_assessment": assessment.model_dump(),
            "proposed_actions": proposed_actions,
            "state": next_state,
        }
