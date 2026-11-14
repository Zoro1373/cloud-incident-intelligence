"""Hindsight memory package exports."""

from backend.app.services.memory.classifier import KnowledgeClassifier
from backend.app.services.memory.client import HindsightMemoryService, HindsightServiceError
from backend.app.services.memory.fake_client import FakeHindsightClient
from backend.app.services.memory.retain_gate import (
    MemoryRetentionError,
    RetainGate,
    UnverifiedMemoryRetentionError,
)
from backend.app.services.memory.sample_memories import (
    SAMPLE_INCIDENT_DNS,
    SAMPLE_INCIDENT_POSTGRES,
    SAMPLE_INCIDENT_REDIS,
    SAMPLE_MEMORIES,
    seed_sample_memories,
)

__all__ = [
    "HindsightMemoryService",
    "HindsightServiceError",
    "FakeHindsightClient",
    "RetainGate",
    "MemoryRetentionError",
    "UnverifiedMemoryRetentionError",
    "KnowledgeClassifier",
    "seed_sample_memories",
    "SAMPLE_MEMORIES",
    "SAMPLE_INCIDENT_POSTGRES",
    "SAMPLE_INCIDENT_REDIS",
    "SAMPLE_INCIDENT_DNS",
]
