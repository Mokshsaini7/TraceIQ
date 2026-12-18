"""Strict schemas for the 5-Agent Architecture in BugDiag.
"""

from typing import Any, Dict, List, Optional, Literal
from pydantic import BaseModel, Field, ConfigDict

class TriageReasoning(BaseModel):
    severity_reason: str = "Assessment reason was not provided by this legacy result."
    priority_reason: str = "Assessment reason was not provided by this legacy result."
    component_reason: str = "Component evidence was not available in this legacy result."
    evidence: List[str] = Field(default_factory=list)


class TriageResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: str = Field(..., description="Evidence-based bug category")
    severity: Literal["critical", "high", "medium", "low"]
    priority: Literal["p1", "p2", "p3", "p4"]
    affected_component: str = Field("Unknown", description="Most likely affected module, or Unknown")
    programming_language: str
    framework: Optional[str] = None
    confidence_score: float = Field(0.0, ge=0.0, le=1.0)
    reasoning: TriageReasoning = Field(default_factory=TriageReasoning)
    missing_information: List[str] = Field(default_factory=list)
    completeness_score: float = Field(..., ge=0.0, le=1.0)

class StackFrameInfo(BaseModel):
    file: str
    line: Optional[int] = None
    function: Optional[str] = None
    class_name: Optional[str] = None
    code_context: Optional[str] = None


class FailurePoint(BaseModel):
    file: Optional[str] = None
    class_name: Optional[str] = None
    method: Optional[str] = None
    line: Optional[int] = None


class LogAnalysisResult(BaseModel):
    """Stable, machine-readable forensic result emitted by LogAnalysisAgent."""
    has_stack_trace: bool
    detected_format: str = "unknown"
    frame_count: int = Field(0, ge=0)
    analysis_summary: Optional[str] = None
    exception_type: Optional[str] = None
    error_message: Optional[str] = None
    stack_frames: List[StackFrameInfo] = Field(default_factory=list)
    suspect_files: List[str] = Field(default_factory=list)
    technical_evidence: List[str] = Field(default_factory=list)
    failure_point: Optional[FailurePoint] = None
    code_path: List[StackFrameInfo] = Field(default_factory=list)
    confidence_score: float = Field(0.0, ge=0.0, le=1.0)

class HistoricalMatchReference(BaseModel):
    defect_id: str
    source_repo: str
    original_issue_id: str
    title: str
    similarity_score: float
    resolution: Optional[str] = None
    url: Optional[str] = None

class RootCauseHypothesis(BaseModel):
    """Ranked, evidence-linked candidate cause. Confidence is an evidence score, not probability."""
    rank: int = Field(..., ge=1)
    title: str
    explanation: str
    technical_cause: str = ""
    affected_component: str = "Unknown"
    failure_point: Optional[FailurePoint] = None
    supporting_evidence: List[str] = Field(default_factory=list)
    historical_reference_ids: List[str] = Field(default_factory=list)
    agent_reasoning: List[str] = Field(default_factory=list)
    missing_evidence: List[str] = Field(default_factory=list)
    confidence: float = Field(..., ge=0.0, le=1.0)
    confidence_level: Literal["Very Low", "Low", "Moderate", "High", "Very High"] = "Very Low"


class RootCauseResult(BaseModel):
    identified_root_cause: str
    explanation: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    supporting_evidence: List[str] = Field(default_factory=list)
    historical_matches: List[HistoricalMatchReference] = Field(default_factory=list)
    hypotheses: List[RootCauseHypothesis] = Field(default_factory=list)
    historical_evidence: List[str] = Field(default_factory=list)
    agent_reasoning: List[str] = Field(default_factory=list)
    missing_evidence: List[str] = Field(default_factory=list)
    retrieval_summary: Dict[str, Any] = Field(default_factory=dict)
    limitations: List[str] = Field(default_factory=list)

class DuplicateMatch(BaseModel):
    defect_id: str
    source_repo: str
    original_issue_id: str
    title: str
    similarity_score: float = Field(..., ge=0.0, le=1.0)
    retrieval_method: str = "hybrid_rrf"  # semantic | bm25 | hybrid_rrf
    resolution: Optional[str] = None
    source_url: Optional[str] = None
    match_type: Literal["duplicate", "related", "weak"] = "weak"
    match_explanation: str = "Retrieved by the configured historical search; inspect the source before treating it as a duplicate."

class DuplicateDetectionResult(BaseModel):
    # is_duplicate is retained for older clients; classification is the authoritative status.
    is_duplicate: bool
    highest_similarity: float = Field(0.0, ge=0.0, le=1.0)
    potential_duplicates: List[DuplicateMatch] = Field(default_factory=list)
    classification: Literal["Duplicate", "Related", "New", "Insufficient Evidence"] = "Insufficient Evidence"
    classification_reason: str = "No historical candidate evidence was available."
    ranked_matches: List[DuplicateMatch] = Field(default_factory=list)
    candidate_count: int = Field(0, ge=0)
    evidence_status: Literal["available", "no_candidates", "invalid_candidates"] = "no_candidates"
    thresholds: Dict[str, float] = Field(default_factory=dict)
    limitations: List[str] = Field(default_factory=list)

class FixRecommendation(BaseModel):
    """Backward-compatible, evidence-linked remediation recommendation."""
    title: str
    description: str
    diff_snippet: Optional[str] = None
    is_verified_from_history: bool = False
    source_defect_id: Optional[str] = None
    category: str = "investigation"
    affected_files: List[str] = Field(default_factory=list)
    related_hypothesis_rank: Optional[int] = Field(None, ge=1)
    related_hypothesis_title: Optional[str] = None
    supporting_evidence: List[str] = Field(default_factory=list)
    historical_source_references: List[str] = Field(default_factory=list)
    confidence_score: float = Field(0.0, ge=0.0, le=1.0)
    validation_steps: List[str] = Field(default_factory=list)
    risk_limitations: List[str] = Field(default_factory=list)
    verification_status: Literal["unverified", "verified"] = "unverified"
    urgency: Literal["immediate", "high", "normal", "low"] = "normal"


class RemediationResult(BaseModel):
    verified_fixes: List[FixRecommendation] = Field(default_factory=list)
    suggested_fixes: List[FixRecommendation] = Field(default_factory=list)
    rationale: str
    historical_references: List[HistoricalMatchReference] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    verification_summary: str = "No fixes have been independently verified."
