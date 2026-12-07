"""Evidence-grounded remediation recommendations.

Recommendations are investigation guidance unless a change is independently applied
and verified. Historical resolution text is never promoted to a verified fix.
"""
import math
from typing import Any, Dict, List, Optional

from bugdiag.schemas.agent import (
    RemediationResult, FixRecommendation, HistoricalMatchReference,
    TriageResult, LogAnalysisResult, RootCauseResult, DuplicateDetectionResult,
)
from bugdiag.core.logging import get_logger

logger = get_logger("agents.remediation")


class RemediationAgent:
    """Build targeted, traceable remediation from the upstream agent outputs."""

    RELATED_MIN_SCORE = 0.62

    @staticmethod
    def _safe_score(value: Any) -> float:
        try:
            score = float(value)
        except (TypeError, ValueError, OverflowError):
            return 0.0
        if not math.isfinite(score):
            return 0.0
        return max(0.0, min(1.0, score))

    @staticmethod
    def _urgency(triage: TriageResult) -> str:
        if triage.severity == "critical" or triage.priority == "p1":
            return "immediate"
        if triage.severity == "high" or triage.priority == "p2":
            return "high"
        if triage.severity == "low" or triage.priority == "p4":
            return "low"
        return "normal"

    @staticmethod
    def _category(triage: TriageResult) -> str:
        value = (triage.category or "").casefold()
        if any(x in value for x in ("security", "auth", "permission")):
            return "security"
        if any(x in value for x in ("performance", "memory", "concurrency")):
            return "performance"
        if any(x in value for x in ("network", "configuration", "dependency")):
            return "configuration"
        if any(x in value for x in ("null", "index", "exception", "crash")):
            return "defect_correction"
        return "investigation"

    @staticmethod
    def _hypotheses(root_cause: RootCauseResult) -> List[Any]:
        if root_cause.hypotheses:
            return sorted(root_cause.hypotheses, key=lambda item: item.rank)
        # Compatibility with reports created before ranked hypotheses existed.
        from types import SimpleNamespace
        return [SimpleNamespace(
            rank=1, title=root_cause.identified_root_cause or "Cause not established",
            explanation=root_cause.explanation or "Available evidence does not establish a root cause.",
            technical_cause=root_cause.explanation or "Gather more evidence before changing code.",
            affected_component="Unknown", failure_point=None,
            supporting_evidence=root_cause.supporting_evidence or [],
            historical_reference_ids=[], missing_evidence=root_cause.missing_evidence or [],
            confidence=root_cause.confidence,
        )]

    def _historical_candidates(
        self, similar_defects: List[Dict[str, Any]],
        duplicate_detection: Optional[DuplicateDetectionResult]
    ) -> List[Dict[str, Any]]:
        if duplicate_detection is not None:
            if duplicate_detection.classification not in {"Duplicate", "Related"}:
                return []
            threshold = self._safe_score(
                (duplicate_detection.thresholds or {}).get("related", self.RELATED_MIN_SCORE)
            ) or self.RELATED_MIN_SCORE
            candidates = [
                item.model_dump() for item in duplicate_detection.ranked_matches
                if item.match_type in {"duplicate", "related"}
                and self._safe_score(item.similarity_score) >= threshold
            ]
        else:
            # Legacy callers can still pass raw RAG matches. Exclude weak matches.
            candidates = [
                dict(item) for item in (similar_defects or [])
                if self._safe_score(item.get("similarity_score")) > 0.0
            ]
        candidates.sort(key=lambda item: self._safe_score(item.get("similarity_score")), reverse=True)
        return candidates[:5]

    def analyze(
        self, triage: TriageResult, log_analysis: LogAnalysisResult,
        root_cause: RootCauseResult, similar_defects: List[Dict[str, Any]],
        duplicate_detection: Optional[DuplicateDetectionResult] = None,
    ) -> RemediationResult:
        historical_refs: List[HistoricalMatchReference] = []
        historical_notes: List[FixRecommendation] = []
        candidates = self._historical_candidates(similar_defects or [], duplicate_detection)

        for item in candidates:
            defect_id = str(item.get("defect_id") or "").strip()
            if not defect_id:
                continue
            original_id = str(item.get("original_issue_id") or defect_id)
            source_repo = str(item.get("source_repo") or "Unknown")
            title = str(item.get("title") or "Untitled historical defect")
            resolution = str(item.get("resolution") or "").strip()
            score = self._safe_score(item.get("similarity_score"))
            source_url = item.get("source_url") or item.get("url")
            ref = HistoricalMatchReference(
                defect_id=defect_id, source_repo=source_repo,
                original_issue_id=original_id, title=title,
                similarity_score=score, resolution=resolution or None, url=source_url,
            )
            historical_refs.append(ref)
            if resolution:
                historical_notes.append(FixRecommendation(
                    title=f"Historical resolution to review — {original_id}",
                    description=(
                        f"Historical record {original_id} ({source_repo}) documents: {resolution}\n\n"
                        "This is source-dataset text, not a verified patch. TraceIQ has not independently "
                        "checked out, applied, or tested the original change. Compare its failure mechanism "
                        "and affected code path with the current hypothesis before reusing it."
                    ),
                    diff_snippet=None, is_verified_from_history=False,
                    source_defect_id=original_id, category="historical_reference",
                    historical_source_references=[original_id],
                    supporting_evidence=[f"Historical retrieval relevance indicator: {score:.3f} (not a probability)."],
                    confidence_score=round(min(score, root_cause.confidence), 2),
                    validation_steps=[
                        "Open the cited historical issue and inspect its original discussion or patch.",
                        "Confirm the same failure mechanism and affected component exist in this submission.",
                        "If adapted, add a regression test and run the relevant test suite.",
                    ],
                    risk_limitations=["Historical resolution text may be incomplete, outdated, or unrelated to the current code version."],
                    verification_status="unverified", urgency=self._urgency(triage),
                ))

        urgency = self._urgency(triage)
        category = self._category(triage)
        recommendations: List[FixRecommendation] = []
        for hypothesis in self._hypotheses(root_cause)[:3]:
            fp = hypothesis.failure_point or log_analysis.failure_point
            affected_files: List[str] = []
            if fp and fp.file:
                affected_files.append(fp.file)
            for frame in (log_analysis.stack_frames or [])[:3]:
                if frame.file and frame.file not in affected_files:
                    affected_files.append(frame.file)
            for suspect in log_analysis.suspect_files or []:
                if suspect and suspect not in affected_files:
                    affected_files.append(suspect)
            affected_files = affected_files[:5]

            evidence = list(hypothesis.supporting_evidence or [])
            if log_analysis.exception_type:
                evidence.append(f"Parsed exception: {log_analysis.exception_type}.")
            if log_analysis.error_message:
                evidence.append(f"Parsed error: {log_analysis.error_message[:300]}")
            if fp and (fp.file or fp.method or fp.line):
                location = " / ".join(str(v) for v in (fp.file, fp.method, fp.line) if v is not None)
                evidence.append(f"Failure location from log analysis: {location}.")
            evidence.append(
                f"Triage context: severity={triage.severity}, priority={triage.priority}, "
                f"component={triage.affected_component}, language={triage.programming_language}, category={triage.category}."
            )
            evidence = list(dict.fromkeys(evidence))

            if affected_files:
                location_text = " Inspect " + ", ".join(affected_files) + " first."
            else:
                location_text = " No specific source file was established by the parsed logs."
            missing = list(hypothesis.missing_evidence or [])
            if not log_analysis.stack_frames and not log_analysis.failure_point:
                missing.append("A parsed failure location is unavailable.")
            if not log_analysis.error_message:
                missing.append("A specific error message is unavailable.")
            if not hypothesis.supporting_evidence and not evidence:
                missing.append("No direct technical evidence supports a code-level change.")

            explanation = (
                f"This recommendation targets hypothesis #{hypothesis.rank}: {hypothesis.title}. "
                f"{hypothesis.explanation} Investigation focus: {hypothesis.technical_cause}"
                f"{location_text} Affected component: {hypothesis.affected_component or triage.affected_component}."
            )
            if missing:
                explanation += " Do not apply a speculative patch until the missing evidence is collected."

            validation = [
                "Reproduce the reported failure using the submitted reproduction steps; record the observed result.",
                "Add or update a focused unit test for the suspected failing condition.",
                "Run the relevant existing unit tests for the affected module.",
                "Run relevant integration tests to check the component boundary and expected behavior.",
                "Run a regression test confirming the original failure no longer occurs without changing expected successful behavior.",
            ]
            if log_analysis.exception_type:
                validation.insert(0, f"Confirm the proposed change prevents the observed {log_analysis.exception_type} under the same input and environment.")
            if not log_analysis.stack_frames and not log_analysis.failure_point:
                validation.insert(0, "Capture a complete stack trace and identify the first application-owned failing frame before editing source.")

            related_ids = [
                ref.original_issue_id for ref in historical_refs
                if ref.original_issue_id in (hypothesis.historical_reference_ids or [])
            ]
            # If the root-cause agent did not carry IDs forward, only cite relevant matches
            # surfaced by duplicate detection, never all raw retrieval candidates.
            if not related_ids:
                related_ids = [ref.original_issue_id for ref in historical_refs[:2]]

            score = self._safe_score(hypothesis.confidence)
            evidence_coverage = min(1.0, 0.45 + (0.12 if log_analysis.exception_type else 0)
                                    + (0.12 if log_analysis.stack_frames or log_analysis.failure_point else 0)
                                    + (0.08 if affected_files else 0)
                                    + (0.08 if hypothesis.supporting_evidence else 0)
                                    + (0.05 if related_ids else 0))
            confidence = round(min(score, evidence_coverage), 2)
            risks = ["Recommendation is unverified guidance; no patch was applied or tested by this agent."]
            risks.extend(missing)
            if not related_ids:
                risks.append("No sufficiently relevant historical duplicate/related record was available.")
            recommendations.append(FixRecommendation(
                title=f"Investigate: {hypothesis.title}",
                description=explanation, diff_snippet=None,
                is_verified_from_history=False, source_defect_id=None,
                category=category, affected_files=affected_files,
                related_hypothesis_rank=hypothesis.rank,
                related_hypothesis_title=hypothesis.title,
                supporting_evidence=evidence,
                historical_source_references=related_ids,
                confidence_score=confidence, validation_steps=validation,
                risk_limitations=list(dict.fromkeys(risks)),
                verification_status="unverified", urgency=urgency,
            ))

        limitations = [
            "Confidence scores are evidence-coverage indicators, not calibrated probabilities.",
            "No suggested change is represented as applied, tested, or independently verified.",
        ]
        if not candidates:
            limitations.append("No historical record met the Duplicate Detection Agent's relevant-match criteria.")
        if root_cause.missing_evidence:
            limitations.extend(root_cause.missing_evidence)
        if not log_analysis.stack_frames and not log_analysis.failure_point:
            limitations.append("No reliable source file and line could be targeted from the submitted logs.")

        rationale = (
            f"Generated {len(recommendations)} hypothesis-linked recommendation(s) from "
            f"{len(historical_refs)} relevant historical record(s). Urgency is {urgency} based on "
            f"triage severity={triage.severity} and priority={triage.priority}. "
            "Historical resolutions remain unverified source notes; verified_fixes is intentionally empty."
        )
        logger.info("Evidence-grounded remediation generated: %d recommendations, %d relevant historical notes",
                    len(recommendations), len(historical_notes))
        return RemediationResult(
            verified_fixes=[], suggested_fixes=historical_notes + recommendations,
            rationale=rationale, historical_references=historical_refs,
            limitations=list(dict.fromkeys(limitations)),
            verification_summary="No fixes were independently applied and verified; all recommendations are unverified.",
        )
