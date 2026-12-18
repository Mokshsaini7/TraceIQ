"""Evidence-first Root Cause Agent.

Produces ranked hypotheses and keeps retrieved facts separate from model/rule reasoning.
Confidence is a deterministic evidence-coverage score, not a calibrated probability.
"""
from typing import Any, Dict, List, Tuple

from bugdiag.schemas.agent import (
    RootCauseResult, RootCauseHypothesis, HistoricalMatchReference,
    TriageResult, LogAnalysisResult,
)
from bugdiag.core.logging import get_logger
from bugdiag.core.config import get_settings

logger = get_logger("agents.root_cause")


class RootCauseAgent:
    """Generate cautious, ranked root-cause hypotheses from agent outputs and RAG matches."""

    CATEGORY_HYPOTHESES = {
        "NullPointer": (
            "Possible null or missing-value access",
            "A value expected by the failing operation may be null, absent, or not initialized.",
            "Validate the value at the first failing frame and trace its assignment and lifecycle."
        ),
        "Memory": (
            "Possible memory or resource exhaustion",
            "The process may be exhausting heap, native memory, or another constrained resource.",
            "Inspect memory metrics, allocation sizes, retained objects, and cleanup paths."
        ),
        "Concurrency": (
            "Possible concurrency or synchronization defect",
            "Concurrent operations may be accessing shared state without adequate ordering or synchronization.",
            "Inspect shared state, lock ownership, race windows, and thread interleavings."
        ),
        "IndexOutOfBounds": (
            "Possible invalid collection or buffer index",
            "An index or range may be outside the valid bounds of the target collection or buffer.",
            "Capture the index and collection length at the failure point and review boundary conditions."
        ),
        "Network": (
            "Possible network or connection failure",
            "The failure may originate from an unavailable endpoint, timeout, DNS, TLS, or connection lifecycle issue.",
            "Check endpoint health, DNS, connection pools, timeouts, TLS, and response codes."
        ),
        "Configuration": (
            "Possible configuration or dependency mismatch",
            "A required setting, path, dependency, or runtime configuration may be missing or incompatible.",
            "Compare effective runtime configuration and dependency versions with a working environment."
        ),
    }

    EXCEPTION_HINTS = (
        (("nullpointer", "noneType", "nil"), "Possible null or missing-value access",
         "The exception name or message indicates an attempted operation on a missing value."),
        (("outofmemory", "memoryerror", "heap space"), "Possible memory or resource exhaustion",
         "The exception name or message indicates memory allocation or capacity exhaustion."),
        (("indexoutofbounds", "arrayindexoutofbounds", "indexerror"), "Possible invalid collection or buffer index",
         "The exception name or message indicates an invalid index or range."),
        (("timeout", "connectionrefused", "unknownhost", "socket"), "Possible network or connection failure",
         "The exception name or message indicates a connection, name-resolution, or timeout failure."),
        (("deadlock", "concurrent", "race condition"), "Possible concurrency or synchronization defect",
         "The exception name or message contains concurrency-related indicators."),
        (("configuration", "missing environment", "modulenotfound", "classnotfound"), "Possible configuration or dependency mismatch",
         "The exception name or message indicates a missing dependency or configuration.")
    )

    def __init__(self):
        self.strong_threshold = float(get_settings().SIMILARITY_THRESHOLD)

    @staticmethod
    def _level(score: float) -> str:
        pct = score * 100
        if pct >= 90: return "Very High"
        if pct >= 75: return "High"
        if pct >= 50: return "Moderate"
        if pct >= 25: return "Low"
        return "Very Low"

    @staticmethod
    def _safe_score(value: Any) -> float:
        try:
            score = float(value or 0.0)
        except (TypeError, ValueError):
            return 0.0
        if score != score:  # NaN
            return 0.0
        return max(0.0, min(1.0, score))

    @staticmethod
    def _match_text(match: Dict[str, Any]) -> str:
        return " ".join(str(match.get(k) or "") for k in
                        ("title", "description", "stack_trace", "resolution", "matched_chunk")).lower()

    def _candidate(self, title: str, description: str, triage: TriageResult,
                   log: LogAnalysisResult, matches: List[Dict[str, Any]]) -> Tuple[str, str, str]:
        category = (triage.category or "").replace(" ", "")
        candidate = self.CATEGORY_HYPOTHESES.get(category)
        exc_text = f"{log.exception_type or ''} {log.error_message or ''}".lower()
        for needles, name, detail in self.EXCEPTION_HINTS:
            if any(n.lower() in exc_text for n in needles):
                # Prefer concrete exception evidence over a broad triage keyword bucket.
                if candidate is None or category in {"General", "Unknown"}:
                    candidate = (name, detail, "Inspect the first failing frame and validate the relevant runtime values.")
                break
        if candidate:
            return candidate
        if matches:
            best = matches[0]
            return (
                "Historical analogue requires investigation",
                "The retrieved records are potentially related, but the available fields do not establish that their underlying cause matches this submission.",
                "Compare the exact failure mechanism and affected code path with the retrieved records before adopting their diagnosis."
            )
        return (
            "Cause not yet established",
            "The submitted evidence is insufficient to identify a reliable root cause. This result is an investigation lead, not a confirmed diagnosis.",
            "Collect the complete error message, stack trace, reproduction steps, runtime context, and code around the failing operation."
        )

    def analyze(self, title: str, description: str, triage: TriageResult,
                log_analysis: LogAnalysisResult, similar_defects: List[Dict[str, Any]]) -> RootCauseResult:
        similar_defects = similar_defects or []
        matches: List[HistoricalMatchReference] = []
        for d in similar_defects[:5]:
            matches.append(HistoricalMatchReference(
                defect_id=str(d.get("defect_id", "")),
                source_repo=str(d.get("source_repo", "Unknown")),
                original_issue_id=str(d.get("original_issue_id", "Unknown")),
                title=str(d.get("title", "Untitled")),
                similarity_score=self._safe_score(d.get("similarity_score", 0.0)),
                resolution=d.get("resolution"), url=d.get("source_url")
            ))

        historical_evidence: List[str] = []
        for d in similar_defects[:5]:
            parts = [f"Retrieved historical defect {d.get('original_issue_id') or d.get('defect_id')}: {d.get('title') or 'Untitled'}."]
            if d.get("description"):
                parts.append(f"Description: {str(d['description'])[:350]}")
            if d.get("resolution"):
                parts.append(f"Recorded resolution: {str(d['resolution'])[:350]}")
            if d.get("stack_trace"):
                parts.append(f"Recorded error/trace: {str(d['stack_trace'])[:250]}")
            parts.append(f"Retrieval relevance indicator: {self._safe_score(d.get('similarity_score', 0.0)):.3f} (not a probability).")
            historical_evidence.append(" ".join(parts))

        evidence: List[str] = []
        if log_analysis.exception_type:
            evidence.append(f"Log Analysis Agent identified exception type: {log_analysis.exception_type}.")
        if log_analysis.error_message:
            evidence.append(f"Log Analysis Agent extracted error message: {log_analysis.error_message[:350]}")
        fp = log_analysis.failure_point
        if fp and (fp.file or fp.line or fp.method):
            evidence.append("Parsed failure point: " + " / ".join(str(x) for x in (fp.file, fp.method, fp.line) if x is not None))
        elif log_analysis.stack_frames:
            frame = log_analysis.stack_frames[0]
            evidence.append(f"First parsed stack frame: {frame.file}" + (f":{frame.line}" if frame.line else "") + (f" in {frame.function}" if frame.function else ""))
        evidence.append(f"Triage Agent classified the issue as {triage.category} in component {triage.affected_component}; this classification is a signal, not proof of cause.")
        if matches and not any(m.similarity_score >= self.strong_threshold for m in matches):
            evidence.append("Historical records were retrieved, but none met the threshold for a strong match. Treat them as low-confidence leads only.")

        missing: List[str] = []
        if not log_analysis.exception_type: missing.append("A recognizable exception type was not available.")
        if not log_analysis.error_message: missing.append("A specific error message was not available.")
        if not log_analysis.stack_frames: missing.append("No parsed stack frames were available to confirm the failure location.")
        if not description.strip(): missing.append("A detailed bug description was not supplied.")
        if not similar_defects: missing.append("No historical defect records were retrieved.")
        elif not any(m.similarity_score >= self.strong_threshold for m in matches):
            missing.append("No retrieved historical record met the configured strong-relevance threshold.")

        name, explanation, investigation = self._candidate(title, description, triage, log_analysis, similar_defects)
        max_similarity = max((m.similarity_score for m in matches), default=0.0)
        # Transparent evidence coverage score; it is deliberately not a probability.
        score = 0.12
        if len(description.strip()) >= 80: score += 0.08
        if log_analysis.exception_type: score += 0.14
        if log_analysis.error_message: score += 0.10
        if log_analysis.stack_frames: score += 0.18
        if fp and (fp.file or fp.method or fp.line): score += 0.08
        if triage.affected_component and triage.affected_component != "Unknown": score += 0.05
        if max_similarity >= self.strong_threshold: score += 0.12
        elif max_similarity >= 0.35: score += 0.05
        if len(matches) >= 2 and max_similarity >= 0.35: score += 0.03
        score = round(min(0.80, score), 2)

        refs = [m.original_issue_id for m in matches if m.similarity_score >= 0.35]
        reasoning = [
            f"Candidate selected from triage category '{triage.category}' and available log signals.",
            "Historical similarity is supporting context only; it does not establish causation.",
            f"Confidence is an evidence-coverage score capped at 0.80; configured strong-match threshold is {self.strong_threshold:.2f}."
        ]

        # Keep the primary triage candidate and add an independent exception-driven
        # candidate only when the log signal points to a materially different mechanism.
        candidate_specs = [(name, explanation, investigation)]
        exception_text = f"{log_analysis.exception_type or ''} {log_analysis.error_message or ''}".lower()
        for needles, exception_name, exception_detail in self.EXCEPTION_HINTS:
            if any(needle.lower() in exception_text for needle in needles):
                if exception_name.casefold() != name.casefold():
                    candidate_specs.append((
                        exception_name,
                        exception_detail,
                        "Inspect the first failing frame and validate the runtime values or operation indicated by the exception."
                    ))
                break

        hypotheses: List[RootCauseHypothesis] = []
        for index, (candidate_name, candidate_explanation, candidate_investigation) in enumerate(candidate_specs[:3], start=1):
            candidate_score = round(max(0.05, score - (index - 1) * 0.12), 2)
            candidate_reasoning = list(reasoning)
            if index > 1:
                candidate_reasoning.append("This is an alternative hypothesis derived from a distinct exception signal; verify it independently.")
            hypotheses.append(RootCauseHypothesis(
                rank=index, title=candidate_name, explanation=candidate_explanation,
                technical_cause=candidate_investigation, affected_component=triage.affected_component or "Unknown",
                failure_point=fp, supporting_evidence=evidence,
                historical_reference_ids=refs, agent_reasoning=candidate_reasoning,
                missing_evidence=missing, confidence=candidate_score,
                confidence_level=self._level(candidate_score)
            ))
        # The top-ranked hypothesis remains the backwards-compatible summary.
        score = hypotheses[0].confidence
        limitations = ["Confidence is a deterministic evidence-coverage score, not a calibrated probability."]
        if not self._level(score) in {"High", "Very High"}:
            limitations.append("The primary hypothesis should be validated by inspecting the failing code and reproducing the issue.")
        if not similar_defects:
            limitations.append("No historical evidence was available; reasoning is based on the submitted triage and log-analysis outputs.")

        logger.info("Root cause hypotheses generated: %d ranked candidates, evidence score %.2f", len(hypotheses), score)
        return RootCauseResult(
            identified_root_cause=name, explanation=explanation, confidence=score,
            supporting_evidence=evidence, historical_matches=matches,
            hypotheses=hypotheses, historical_evidence=historical_evidence,
            agent_reasoning=reasoning, missing_evidence=missing,
            retrieval_summary={
                "total_records_retrieved": len(similar_defects),
                "relevant_records": len([m for m in matches if m.similarity_score >= 0.35]),
                "strong_matches": len([m for m in matches if m.similarity_score >= self.strong_threshold]),
                "knowledge_base_used": bool(similar_defects),
                "top_k": 5
            },
            limitations=limitations
        )
