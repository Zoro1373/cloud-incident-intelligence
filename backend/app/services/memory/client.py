"""Hindsight Persistent Memory Service.

Integrates the official Vectorize hindsight_client SDK, implementing:
- Dual-bank isolation: iir-verified (human confirmed) and iir-investigations (unverified)
- RetainGate pre-flight enforcement for verified bank
- Recall with bank-origin provenance stamping (VERIFIED vs UNVERIFIED)
- Reflect agentic synthesis returning advisory hypotheses
- Safe error handling, secret redaction, and optional fail-open fallback
"""

import logging
from typing import Any, Dict, List, Optional
from hindsight_client import Hindsight

from backend.app.core.config import settings
from backend.app.core.logging import SecretRedactionFilter
from backend.app.schemas.memory import (
    IncidentMemoryRecord,
    MemoryProvenance,
    RecalledMemoryItem,
    RecallResponse,
    ReflectResponse,
    parse_canonical_header,
)
from backend.app.services.memory.fake_client import FakeHindsightClient
from backend.app.services.memory.retain_gate import RetainGate

logger = logging.getLogger("cloud_incident_intelligence.memory")
redaction_filter = SecretRedactionFilter()


class HindsightServiceError(Exception):
    """Exception raised when Hindsight operations fail or time out."""

    pass


class HindsightMemoryService:
    """Service wrapping Hindsight operations with safety gates, provenance, and redaction."""

    def __init__(
        self,
        client: Optional[Any] = None,
        retain_gate: Optional[RetainGate] = None,
    ) -> None:
        self.retain_gate = retain_gate or RetainGate()

        if client is not None:
            self._client = client
        elif settings.is_hindsight_configured:
            logger.info("Initializing live Hindsight client connecting to %s", settings.HINDSIGHT_BASE_URL)
            self._client = Hindsight(
                base_url=settings.HINDSIGHT_BASE_URL,
                api_key=settings.HINDSIGHT_API_KEY.get_secret_value(),
                timeout=30.0,
            )
        else:
            logger.info("Hindsight API key not configured; using FakeHindsightClient for local execution.")
            self._client = FakeHindsightClient(base_url=settings.HINDSIGHT_BASE_URL)

    def _sanitize_error(self, err: Exception) -> str:
        """Sanitize error messages to ensure no credentials or tokens leak."""
        raw_msg = str(err)
        # Redact with logging filter
        sanitized = redaction_filter.redact_text(raw_msg)
        # Explicit check for Hindsight API key
        raw_key = settings.HINDSIGHT_API_KEY.get_secret_value()
        if raw_key and raw_key in sanitized:
            sanitized = sanitized.replace(raw_key, "[REDACTED]")
        return sanitized

    async def retain_verified_incident(self, record: IncidentMemoryRecord) -> Dict[str, Any]:
        """Retain a human-confirmed incident resolution into the verified bank.

        Enforces RetainGate validation and content SHA-256 deduplication.
        """
        # 1. Enforce RetainGate validation
        self.retain_gate.validate_for_verified_bank(record)

        # 2. Check for duplicate content
        content_hash = record.compute_sha256()
        is_dup, existing_op = self.retain_gate.is_duplicate(content_hash)
        if is_dup:
            logger.info("Skipping duplicate memory retention for incident %s (hash: %s)", record.incident_id, content_hash[:8])
            return {
                "success": True,
                "duplicate": True,
                "bank_id": settings.HINDSIGHT_BANK_VERIFIED,
                "operation_id": existing_op,
                "content_sha256": content_hash,
                "incident_id": record.incident_id,
            }

        # 3. Format canonical content & tags
        content = record.to_canonical_content()
        tags = [record.cloud_provider, record.service, record.severity] + record.categories
        bank_id = settings.HINDSIGHT_BANK_VERIFIED

        try:
            if hasattr(self._client, "aretain"):
                resp = await self._client.aretain(
                    bank_id=bank_id,
                    content=content,
                    tags=tags,
                )
            else:
                resp = self._client.retain(
                    bank_id=bank_id,
                    content=content,
                    tags=tags,
                )
            operation_id = getattr(resp, "operation_id", "op_verified_completed")
            self.retain_gate.record_retention(content_hash, str(operation_id), record.incident_id)

            return {
                "success": True,
                "duplicate": False,
                "bank_id": bank_id,
                "operation_id": str(operation_id),
                "content_sha256": content_hash,
                "incident_id": record.incident_id,
            }
        except Exception as e:
            sanitized_err = self._sanitize_error(e)
            logger.error("Failed to retain verified incident %s: %s", record.incident_id, sanitized_err)
            raise HindsightServiceError(f"Hindsight retention failed: {sanitized_err}") from e

    async def retain_investigation_finding(self, record: IncidentMemoryRecord) -> Dict[str, Any]:
        """Retain working hypotheses or candidate diagnostic findings into the investigations bank."""
        content_hash = record.compute_sha256()
        content = record.to_canonical_content()
        tags = [record.cloud_provider, record.service, record.severity] + record.categories
        bank_id = settings.HINDSIGHT_BANK_INVESTIGATIONS

        try:
            if hasattr(self._client, "aretain"):
                resp = await self._client.aretain(
                    bank_id=bank_id,
                    content=content,
                    tags=tags,
                )
            else:
                resp = self._client.retain(
                    bank_id=bank_id,
                    content=content,
                    tags=tags,
                )
            operation_id = getattr(resp, "operation_id", "op_investigation_completed")
            return {
                "success": True,
                "duplicate": False,
                "bank_id": bank_id,
                "operation_id": str(operation_id),
                "content_sha256": content_hash,
                "incident_id": record.incident_id,
            }
        except Exception as e:
            sanitized_err = self._sanitize_error(e)
            logger.error("Failed to retain investigation finding %s: %s", record.incident_id, sanitized_err)
            raise HindsightServiceError(f"Hindsight investigation retention failed: {sanitized_err}") from e

    async def recall_similar_incidents(
        self,
        query: str,
        requesting_agent: str = "ORCH",
        include_investigations: bool = True,
        top_k: int = 5,
        fail_open: bool = False,
    ) -> RecallResponse:
        """Recall similar incidents across memory banks with bank provenance attached to each result."""
        items: List[RecalledMemoryItem] = []

        try:
            # 1. Query the verified bank
            verified_bank_id = settings.HINDSIGHT_BANK_VERIFIED
            if hasattr(self._client, "arecall"):
                verified_resp = await self._client.arecall(
                    bank_id=verified_bank_id,
                    query=query,
                    budget="mid",
                )
            else:
                verified_resp = self._client.recall(
                    bank_id=verified_bank_id,
                    query=query,
                    budget="mid",
                )

            for res in getattr(verified_resp, "results", []):
                text = getattr(res, "text", "")
                meta = parse_canonical_header(text)
                score = 0.0
                if hasattr(res, "scores") and res.scores:
                    if hasattr(res.scores, "final"):
                        score = float(res.scores.final)
                    elif isinstance(res.scores, dict):
                        score = float(res.scores.get("final", res.scores.get("relevance", 0.0)))

                items.append(
                    RecalledMemoryItem(
                        memory_id=str(getattr(res, "id", "")),
                        content=text,
                        bank_id=verified_bank_id,
                        provenance=MemoryProvenance.VERIFIED,
                        score=score,
                        incident_id=meta.get("incident_id"),
                        service=meta.get("service"),
                        categories=meta.get("categories", []),
                        agent_id=meta.get("agent"),
                    )
                )

            # 2. Query the investigations bank if requested
            if include_investigations:
                inv_bank_id = settings.HINDSIGHT_BANK_INVESTIGATIONS
                if hasattr(self._client, "arecall"):
                    inv_resp = await self._client.arecall(
                        bank_id=inv_bank_id,
                        query=query,
                        budget="mid",
                    )
                else:
                    inv_resp = self._client.recall(
                        bank_id=inv_bank_id,
                        query=query,
                        budget="mid",
                    )

                for res in getattr(inv_resp, "results", []):
                    text = getattr(res, "text", "")
                    meta = parse_canonical_header(text)
                    score = 0.0
                    if hasattr(res, "scores") and res.scores:
                        if hasattr(res.scores, "final"):
                            score = float(res.scores.final)
                        elif isinstance(res.scores, dict):
                            score = float(res.scores.get("final", res.scores.get("relevance", 0.0)))

                    items.append(
                        RecalledMemoryItem(
                            memory_id=str(getattr(res, "id", "")),
                            content=text,
                            bank_id=inv_bank_id,
                            provenance=MemoryProvenance.UNVERIFIED,
                            score=score,
                            incident_id=meta.get("incident_id"),
                            service=meta.get("service"),
                            categories=meta.get("categories", []),
                            agent_id=meta.get("agent"),
                        )
                    )

            # Sort combined results by score descending
            items.sort(key=lambda x: x.score, reverse=True)
            trimmed_items = items[:top_k]

            verified_count = sum(1 for it in trimmed_items if it.provenance == MemoryProvenance.VERIFIED)
            unverified_count = sum(1 for it in trimmed_items if it.provenance == MemoryProvenance.UNVERIFIED)

            return RecallResponse(
                query=query,
                requesting_agent=requesting_agent,
                items=trimmed_items,
                verified_count=verified_count,
                unverified_count=unverified_count,
            )

        except Exception as e:
            sanitized_err = self._sanitize_error(e)
            logger.error("Recall query failed for agent %s: %s", requesting_agent, sanitized_err)
            if fail_open:
                logger.warning("Fail-open enabled: returning empty RecallResponse")
                return RecallResponse(
                    query=query,
                    requesting_agent=requesting_agent,
                    items=[],
                    verified_count=0,
                    unverified_count=0,
                )
            raise HindsightServiceError(f"Hindsight recall failed: {sanitized_err}") from e

    async def reflect_on_incidents(
        self,
        query: str,
        bank_id: Optional[str] = None,
        budget: str = "mid",
    ) -> ReflectResponse:
        """Synthesize agentic reflection across incidents, tagged as advisory hypothesis."""
        target_bank = bank_id or settings.HINDSIGHT_BANK_VERIFIED

        try:
            if hasattr(self._client, "areflect"):
                resp = await self._client.areflect(
                    bank_id=target_bank,
                    query=query,
                    budget=budget,
                )
            else:
                resp = self._client.reflect(
                    bank_id=target_bank,
                    query=query,
                    budget=budget,
                )

            synthesis_text = getattr(resp, "text", "")
            sources: List[str] = []
            based_on = getattr(resp, "based_on", None)
            if based_on:
                memories = getattr(based_on, "memories", None) or (
                    based_on.get("memories") if isinstance(based_on, dict) else []
                )
                if memories:
                    for m in memories:
                        if hasattr(m, "id") and m.id:
                            sources.append(str(m.id))
                        elif isinstance(m, dict) and m.get("id"):
                            sources.append(str(m["id"]))
                        elif isinstance(m, str):
                            sources.append(m)

            return ReflectResponse(
                query=query,
                bank_id=target_bank,
                synthesis_text=synthesis_text,
                sources=sources,
                is_advisory_hypothesis=True,
            )
        except Exception as e:
            sanitized_err = self._sanitize_error(e)
            logger.error("Reflection query failed on bank %s: %s", target_bank, sanitized_err)
            raise HindsightServiceError(f"Hindsight reflect failed: {sanitized_err}") from e
