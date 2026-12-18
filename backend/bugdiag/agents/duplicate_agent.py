"""Evidence-first duplicate detection over the shared hybrid-RAG candidates.

Scores are retrieval relevance indicators, not calibrated duplicate probabilities.
The agent does not perform another retrieval pass: it ranks and classifies the
candidate set already retrieved by the orchestrator.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

from bugdiag.core.config import get_settings
from bugdiag.core.logging import get_logger
from bugdiag.schemas.agent import DuplicateDetectionResult, DuplicateMatch

logger = get_logger("agents.duplicate")


class DuplicateDetectionAgent:
    """Classify a submission against historical candidates without overclaiming."""

    def __init__(self, duplicate_threshold: Optional[float] = None,
                 related_threshold: Optional[float] = None, max_matches: Optional[int] = None):
        settings = get_settings()
        self.duplicate_threshold = float(duplicate_threshold if duplicate_threshold is not None else settings.DUPLICATE_THRESHOLD)
        self.related_threshold = float(related_threshold if related_threshold is not None else settings.RELATED_THRESHOLD)
        self.max_matches = int(max_matches if max_matches is not None else settings.DUPLICATE_MAX_MATCHES)
        if not 0.0 <= self.related_threshold <= self.duplicate_threshold <= 1.0:
            raise ValueError("Duplicate thresholds must satisfy 0 <= related <= duplicate <= 1")
        if self.max_matches < 1:
            raise ValueError("max_matches must be at least 1")

    @staticmethod
    def _safe_score(value: Any) -> Optional[float]:
        try:
            score = float(value)
        except (TypeError, ValueError, OverflowError):
            return None
        if not math.isfinite(score):
            return None
        # Retrieval backends should already return [0,1]; clamp defensively.
        return max(0.0, min(1.0, score))

    @staticmethod
    def _text(value: Any, default: str = "Unknown") -> str:
        if value is None:
            return default
        text = str(value).strip()
        return text if text else default

    def _build_match(self, candidate: Dict[str, Any], score: float, rank: int) -> DuplicateMatch:
        if score >= self.duplicate_threshold:
            match_type = "duplicate"
            explanation = (f"Ranked #{rank} with a retrieval relevance score of {score:.3f}, "
                           f"meeting the duplicate review threshold ({self.duplicate_threshold:.2f}). "
                           "This is a candidate for human verification, not proof of identical cause.")
        elif score >= self.related_threshold:
            match_type = "related"
            explanation = (f"Ranked #{rank} with a retrieval relevance score of {score:.3f}; "
                           "the record is related enough to inspect but does not meet the duplicate threshold.")
        else:
            match_type = "weak"
            explanation = (f"Ranked #{rank} with a retrieval relevance score of {score:.3f}; "
                           "this is a weak search result and is not classified as a duplicate or related issue.")
        return DuplicateMatch(
            defect_id=self._text(candidate.get("defect_id")),
            source_repo=self._text(candidate.get("source_repo")),
            original_issue_id=self._text(candidate.get("original_issue_id")),
            title=self._text(candidate.get("title"), "Untitled historical defect"),
            similarity_score=round(score, 4),
            retrieval_method=self._text(candidate.get("retrieval_method"), "hybrid_rrf"),
            resolution=(str(candidate["resolution"]) if candidate.get("resolution") is not None else None),
            source_url=(str(candidate["source_url"]) if candidate.get("source_url") else None),
            match_type=match_type,
            match_explanation=explanation,
        )

    def analyze(self, retrieved_candidates: List[Dict[str, Any]],
                submission_context: Optional[Dict[str, Any]] = None) -> DuplicateDetectionResult:
        """Rank and classify retrieved historical defects.

        `submission_context` is accepted for future richer comparisons and audit
        logging. Current classification is deliberately grounded in the shared
        retriever's scores and does not invent field-level similarity metrics.
        """
        candidates = retrieved_candidates or []
        valid: List[tuple[float, Dict[str, Any]]] = []
        invalid_count = 0
        for candidate in candidates:
            if not isinstance(candidate, dict):
                invalid_count += 1
                continue
            score = self._safe_score(candidate.get("similarity_score"))
            if score is None or not candidate.get("defect_id"):
                invalid_count += 1
                continue
            valid.append((score, candidate))

        valid.sort(key=lambda item: item[0], reverse=True)
        ranked = [self._build_match(candidate, score, rank)
                  for rank, (score, candidate) in enumerate(valid[:self.max_matches], start=1)]
        highest = ranked[0].similarity_score if ranked else 0.0
        duplicate_matches = [m for m in ranked if m.match_type == "duplicate"]

        if not candidates:
            classification = "Insufficient Evidence"
            reason = "No historical candidates were retrieved. TraceIQ cannot determine whether this issue is new or a duplicate until the knowledge base contains searchable records."
            evidence_status = "no_candidates"
            limitations = ["No historical defect candidates were available for comparison."]
        elif not valid:
            classification = "Insufficient Evidence"
            reason = "Candidates were returned, but their identifiers or similarity scores were missing or invalid; no reliable comparison can be made."
            evidence_status = "invalid_candidates"
            limitations = [f"Ignored {invalid_count} candidate record(s) with invalid comparison data."]
        elif highest >= self.duplicate_threshold:
            classification = "Duplicate"
            reason = (f"The strongest historical match scored {highest:.3f}, meeting the configured "
                      f"duplicate review threshold of {self.duplicate_threshold:.2f}. Verify the matching "
                      "failure mechanism and reproduction details before merging reports.")
            evidence_status = "available"
            limitations = ["Similarity is a retrieval relevance indicator, not a calibrated probability or automatic confirmation of identical root cause."]
        elif highest >= self.related_threshold:
            classification = "Related"
            reason = (f"The strongest historical match scored {highest:.3f}, meeting the related threshold "
                      f"({self.related_threshold:.2f}) but not the duplicate threshold ({self.duplicate_threshold:.2f}).")
            evidence_status = "available"
            limitations = ["Related records may share vocabulary or components without sharing the same underlying defect."]
        else:
            classification = "New"
            reason = (f"Historical search returned {len(valid)} valid candidate(s), but the strongest score "
                      f"({highest:.3f}) is below the related threshold ({self.related_threshold:.2f}). "
                      "This is a new-issue assessment relative to the currently indexed knowledge base, not proof that no duplicate exists.")
            evidence_status = "available"
            limitations = ["The new-issue assessment is limited to the records currently indexed and retrieved by TraceIQ."]

        if invalid_count and valid:
            limitations.append(f"Ignored {invalid_count} candidate record(s) with invalid identifiers or similarity scores.")

        result = DuplicateDetectionResult(
            is_duplicate=(classification == "Duplicate"),
            highest_similarity=round(highest, 4),
            potential_duplicates=duplicate_matches,
            classification=classification,
            classification_reason=reason,
            ranked_matches=ranked,
            candidate_count=len(valid),
            evidence_status=evidence_status,
            thresholds={"duplicate": self.duplicate_threshold, "related": self.related_threshold},
            limitations=limitations,
        )
        logger.info("Duplicate detection completed: classification=%s, candidates=%d, highest=%.4f",
                    classification, len(valid), highest)
        return result
