"""Registry of specialist diagnostic agents for the Orchestrator."""

from typing import Dict

from backend.app.agents.specialists.a01_server import ServerVMDiagnosticAgent
from backend.app.agents.specialists.a02_network import NetworkDiagnosticAgent
from backend.app.agents.specialists.a03_database import DatabaseDiagnosticAgent
from backend.app.agents.specialists.a04_kubernetes import KubernetesDiagnosticAgent
from backend.app.agents.specialists.a05_config import ConfigDiagnosticAgent
from backend.app.agents.specialists.base import (
    BaseSpecialistAgent,
    CascadingDiagnosticAgent,
    MonitoringDiagnosticAgent,
    SecurityDiagnosticAgent,
    StorageDiagnosticAgent,
    TrafficDiagnosticAgent,
)


def build_specialist_registry() -> Dict[str, BaseSpecialistAgent]:
    """Instantiate and register the 10 diagnostic specialist agents (A01-A10)."""
    return {
        "A01": ServerVMDiagnosticAgent(),
        "A02": NetworkDiagnosticAgent(),
        "A03": DatabaseDiagnosticAgent(),
        "A04": KubernetesDiagnosticAgent(),
        "A05": ConfigDiagnosticAgent(),
        "A06": TrafficDiagnosticAgent(),
        "A07": StorageDiagnosticAgent(),
        "A08": SecurityDiagnosticAgent(),
        "A09": CascadingDiagnosticAgent(),
        "A10": MonitoringDiagnosticAgent(),
    }


SPECIALIST_REGISTRY: Dict[str, BaseSpecialistAgent] = build_specialist_registry()
