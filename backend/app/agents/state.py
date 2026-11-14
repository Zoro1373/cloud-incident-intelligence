"""LangGraph Orchestrator Graph State definition."""

from typing import Any, Dict, List, Optional
from typing_extensions import TypedDict


class OrchestratorGraphState(TypedDict, total=False):
    """Global state flowing through the cyclical LangGraph incident investigation workflow."""

    incident_id: str
    title: str
    description: str
    cloud_provider: str
    service: str
    environment: str
    severity: str
    symptoms: List[str]
    categories: List[str]
    state: str
    recalled_memories: List[Dict[str, Any]]
    knowledge_classification: Optional[Dict[str, Any]]
    assigned_agents: List[str]
    investigation_tasks: List[Dict[str, Any]]
    agent_reports: List[Dict[str, Any]]
    consolidated_assessment: Optional[Dict[str, Any]]
    proposed_actions: List[Dict[str, Any]]
    errors: List[str]

