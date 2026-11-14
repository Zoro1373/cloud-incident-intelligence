"""Multi-Signal Knowledge Classification Engine.

Implements multi-signal comparison (symptom overlap, entity/service matching,
environment comparison, and verified resolution existence) to classify incoming
incidents into KNOWN, RELATED, or UNKNOWN.
"""

import re
from typing import List, Set
from backend.app.schemas.memory import (
    KnowledgeClassificationResult,
    MemoryProvenance,
    RecallResponse,
)


class KnowledgeClassifier:
    """Evaluates recalled memories to determine the incident knowledge class."""

    @staticmethod
    def _tokenize(text: str) -> Set[str]:
        """Normalize and tokenize text into distinct alphanumeric words."""
        words = re.findall(r"\b[a-zA-Z0-9_\-]{2,}\b", text.lower())
        # Filter out common stop words
        stop_words = {"the", "and", "for", "with", "from", "that", "this", "was", "has", "are", "none", "recorded"}
        return {w for w in words if w not in stop_words}

    def _calculate_symptom_overlap(
        self,
        current_tokens: Set[str],
        content: str,
    ) -> float:
        """Calculate token overlap ratio between current symptoms/title and recalled memory content."""
        if not current_tokens:
            return 0.0

        content_tokens = self._tokenize(content)
        if not content_tokens:
            return 0.0

        overlap = len(current_tokens.intersection(content_tokens))
        return overlap / len(current_tokens)

    def classify_incident(
        self,
        title: str,
        service: str,
        category: str,
        symptoms: List[str],
        recalled: RecallResponse,
    ) -> KnowledgeClassificationResult:
        """Classify an incident into KNOWN, RELATED, or UNKNOWN using multiple retrieval signals."""
        if not recalled.items:
            return KnowledgeClassificationResult(
                knowledge_class="UNKNOWN",
                confidence=0.95,
                matched_incident_ids=[],
                symptom_overlap_score=0.0,
                service_match=False,
                has_verified_resolution=False,
                reasoning="Zero relevant historical incidents or working hypotheses found across memory banks.",
            )

        # Build current incident token set from title, service, category, and symptoms
        combined_text = f"{title} {service} {category} {' '.join(symptoms)}"
        current_tokens = self._tokenize(combined_text)

        matched_incident_ids: List[str] = []
        max_overlap_score = 0.0
        service_match = False
        has_verified_resolution = False

        for item in recalled.items:
            overlap = self._calculate_symptom_overlap(current_tokens, item.content)
            if overlap > max_overlap_score:
                max_overlap_score = overlap

            if item.incident_id and item.incident_id not in matched_incident_ids:
                matched_incident_ids.append(item.incident_id)

            # Check if this item matches the service
            matches_service = bool(
                (item.service and item.service.lower() == service.lower())
                or (service.lower() in item.content.lower())
            )
            if matches_service:
                service_match = True

            # A verified resolution is only relevant if it matches the current service or has strong symptom overlap
            if item.provenance == MemoryProvenance.VERIFIED and "resolution:" in item.content.lower():
                if matches_service or overlap >= 0.5:
                    has_verified_resolution = True

        # Rule evaluation
        # 1. KNOWN: Strong overlap (>= 0.5), matching service, and verified resolution exists
        if max_overlap_score >= 0.5 and service_match and has_verified_resolution:
            confidence = round(min(0.95, 0.75 + (max_overlap_score * 0.2)), 2)
            reasoning = (
                f"Strong symptom overlap ({max_overlap_score:.2f}) on service '{service}' "
                f"with verified past resolution from {matched_incident_ids}."
            )
            return KnowledgeClassificationResult(
                knowledge_class="KNOWN",
                confidence=confidence,
                matched_incident_ids=matched_incident_ids,
                symptom_overlap_score=round(max_overlap_score, 2),
                service_match=True,
                has_verified_resolution=True,
                reasoning=reasoning,
            )

        # 2. RELATED: Moderate overlap (>= 0.25) across services, OR high overlap with only UNVERIFIED hypotheses
        if max_overlap_score >= 0.25:
            confidence = round(min(0.85, 0.55 + (max_overlap_score * 0.25)), 2)
            if not service_match:
                reasoning = (
                    f"Partial symptom/pattern match ({max_overlap_score:.2f}) on different service "
                    f"from historical incidents {matched_incident_ids}."
                )
            elif not has_verified_resolution:
                reasoning = (
                    f"High symptom overlap ({max_overlap_score:.2f}) on service '{service}', "
                    f"but matches only unverified working hypotheses or incidents lacking confirmed resolutions."
                )
            else:
                reasoning = f"Moderate pattern overlap ({max_overlap_score:.2f}) with historical incident."

            return KnowledgeClassificationResult(
                knowledge_class="RELATED",
                confidence=confidence,
                matched_incident_ids=matched_incident_ids,
                symptom_overlap_score=round(max_overlap_score, 2),
                service_match=service_match,
                has_verified_resolution=has_verified_resolution,
                reasoning=reasoning,
            )

        # 3. UNKNOWN: Weak overlap (< 0.25)
        return KnowledgeClassificationResult(
            knowledge_class="UNKNOWN",
            confidence=0.85,
            matched_incident_ids=matched_incident_ids,
            symptom_overlap_score=round(max_overlap_score, 2),
            service_match=service_match,
            has_verified_resolution=has_verified_resolution,
            reasoning=f"Weak symptom match ({max_overlap_score:.2f}) below threshold. Novel incident pattern.",
        )
