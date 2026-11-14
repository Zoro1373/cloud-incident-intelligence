"""Fake Hindsight Client for offline deterministic testing and CI.

Implements the official hindsight_client.Hindsight interface, allowing complete
Retain, Recall, and Reflect operations in memory with configurable failure modes.
"""

import uuid
from typing import Any, Dict, List, Optional
from hindsight_client import (
    RecallResponse,
    RecallResult,
    ReflectResponse,
    RetainResponse,
)


class FakeHindsightClient:
    """In-memory simulation of Hindsight client matching official SDK methods."""

    def __init__(
        self,
        base_url: str = "http://localhost:8888",
        api_key: Optional[str] = None,
        timeout: float = 300.0,
        user_agent: Optional[str] = None,
        max_attempts: int = 3,
    ):
        self.base_url = base_url
        self.api_key = api_key
        self.timeout = timeout
        self.user_agent = user_agent
        self.max_attempts = max_attempts

        # In-memory memory banks storage: bank_id -> list of memory dicts
        self.banks: Dict[str, List[Dict[str, Any]]] = {
            "iir-verified": [],
            "iir-investigations": [],
        }

        # Failure simulation flags
        self.simulate_timeout: bool = False
        self.simulate_error: bool = False

    def _check_simulation_flags(self) -> None:
        """Trigger simulated timeout or error if configured."""
        if self.simulate_timeout:
            raise TimeoutError("FakeHindsightClient: Simulated network request timed out after 30.0s")
        if self.simulate_error:
            raise RuntimeError("FakeHindsightClient: Simulated upstream API failure (HTTP 500)")

    def create_bank(
        self,
        bank_id: str,
        name: Optional[str] = None,
        mission: Optional[str] = None,
        disposition_skepticism: Optional[int] = None,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """Create or initialize a memory bank."""
        self._check_simulation_flags()
        if bank_id not in self.banks:
            self.banks[bank_id] = []
        return {"bank_id": bank_id, "name": name or bank_id, "status": "active"}

    def retain(
        self,
        bank_id: str,
        content: str | List[Dict[str, Any]],
        timestamp: Optional[Any] = None,
        context: Optional[str] = None,
        document_id: Optional[str] = None,
        metadata: Optional[Dict[str, str]] = None,
        tags: Optional[List[str]] = None,
        retain_async: bool = False,
        operation_id: Optional[str] = None,
        **kwargs: Any,
    ) -> RetainResponse:
        """Store content into the specified memory bank."""
        self._check_simulation_flags()
        if bank_id not in self.banks:
            self.banks[bank_id] = []

        mem_id = f"mem_{len(self.banks[bank_id]) + 1}_{uuid.uuid4().hex[:6]}"
        content_str = content if isinstance(content, str) else str(content)

        memory_record = {
            "id": mem_id,
            "content": content_str,
            "context": context,
            "metadata": metadata or {},
            "tags": tags or [],
            "timestamp": timestamp,
        }
        self.banks[bank_id].append(memory_record)

        op_id = operation_id or f"op_{uuid.uuid4().hex[:8]}"
        return RetainResponse(
            success=True,
            bank_id=bank_id,
            items_count=1,
            operation_id=op_id,
            **{"async": retain_async},
        )

    async def aretain(
        self,
        bank_id: str,
        content: str | List[Dict[str, Any]],
        **kwargs: Any,
    ) -> RetainResponse:
        """Async version of retain."""
        return self.retain(bank_id=bank_id, content=content, **kwargs)

    def recall(
        self,
        bank_id: str,
        query: str,
        types: Optional[List[str]] = None,
        max_tokens: int = 4096,
        budget: str = "mid",
        **kwargs: Any,
    ) -> RecallResponse:
        """Search stored memories in bank using token overlap scoring."""
        self._check_simulation_flags()
        records = self.banks.get(bank_id, [])
        query_words = set(query.lower().split())

        scored_results: List[RecallResult] = []
        for rec in records:
            content_lower = rec["content"].lower()
            content_words = set(content_lower.split())

            # Token overlap score
            overlap = len(query_words.intersection(content_words))
            score = (overlap / len(query_words)) if query_words else 0.0

            # If score > 0 or query is contained
            if score > 0 or query.lower() in content_lower:
                relevance = max(score, 0.5 if query.lower() in content_lower else 0.1)
                result = RecallResult(
                    id=rec["id"],
                    text=rec["content"],
                    type="experience",
                    tags=rec["tags"],
                    metadata=rec["metadata"],
                    scores={"final": float(round(relevance, 2)), "semantic": float(round(relevance, 2))},
                )
                scored_results.append(result)

        # Sort by relevance score descending
        scored_results.sort(
            key=lambda r: (r.scores.final if r.scores else 0.0),
            reverse=True,
        )

        return RecallResponse(results=scored_results)

    async def arecall(
        self,
        bank_id: str,
        query: str,
        **kwargs: Any,
    ) -> RecallResponse:
        """Async version of recall."""
        return self.recall(bank_id=bank_id, query=query, **kwargs)

    def reflect(
        self,
        bank_id: str,
        query: str,
        budget: str = "low",
        context: Optional[str] = None,
        **kwargs: Any,
    ) -> ReflectResponse:
        """Synthesize agentic reflection across memories in the bank."""
        self._check_simulation_flags()
        records = self.banks.get(bank_id, [])

        if not records:
            synthesis = f"No historical memories found in bank '{bank_id}' to synthesize reflection for: '{query}'."
            based_on_memories: List[Dict[str, Any]] = []
        else:
            based_on_memories = [{"id": r["id"], "text": r["content"]} for r in records[:5]]
            synthesis = (
                f"Synthesized reflection across {len(records)} incidents in '{bank_id}': "
                f"Historical incidents on services like checkout-api show recurring patterns related to '{query}'. "
                f"Past verified resolutions recommend checking deployment configuration diffs "
                f"and database connection pool limits."
            )

        return ReflectResponse(
            text=synthesis,
            based_on={"memories": based_on_memories},
        )

    async def areflect(
        self,
        bank_id: str,
        query: str,
        **kwargs: Any,
    ) -> ReflectResponse:
        """Async version of reflect."""
        return self.reflect(bank_id=bank_id, query=query, **kwargs)

    def clear(self) -> None:
        """Clear all in-memory banks."""
        self.banks = {
            "iir-verified": [],
            "iir-investigations": [],
        }
        self.simulate_timeout = False
        self.simulate_error = False
