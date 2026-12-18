import math

from bugdiag.agents.remediation_agent import RemediationAgent
from bugdiag.schemas.agent import (
    TriageResult, LogAnalysisResult, RootCauseResult, RootCauseHypothesis,
    DuplicateDetectionResult, DuplicateMatch,
)


def _triage(severity="high", priority="p1"):
    return TriageResult(
        category="Network", severity=severity, priority=priority,
        programming_language="Python", affected_component="API Gateway",
        completeness_score=0.7,
    )


def _logs():
    return LogAnalysisResult(
        has_stack_trace=True, exception_type="TimeoutError",
        error_message="upstream request timed out",
        stack_frames=[{"file": "client.py", "line": 42, "function": "send"}],
        suspect_files=["client.py"],
        technical_evidence=["timeout at upstream request"],
        failure_point={"file": "client.py", "method": "send", "line": 42},
    )


def _root():
    hypothesis = RootCauseHypothesis(
        rank=1, title="Possible network or connection failure",
        explanation="The upstream request may be timing out.",
        technical_cause="Inspect timeout and connection lifecycle configuration.",
        affected_component="API Gateway",
        failure_point={"file": "client.py", "method": "send", "line": 42},
        supporting_evidence=["TimeoutError at client.py:42"],
        historical_reference_ids=["ISSUE-1"],
        confidence=0.72, confidence_level="Moderate",
    )
    return RootCauseResult(
        identified_root_cause=hypothesis.title,
        explanation=hypothesis.explanation, confidence=0.72,
        supporting_evidence=hypothesis.supporting_evidence,
        historical_matches=[], hypotheses=[hypothesis],
    )


def test_recommendation_is_specific_to_ranked_root_cause_and_failure_file():
    result = RemediationAgent().analyze(_triage(), _logs(), _root(), [])
    recommendation = result.suggested_fixes[-1]
    assert recommendation.related_hypothesis_rank == 1
    assert recommendation.related_hypothesis_title == "Possible network or connection failure"
    assert recommendation.affected_files == ["client.py"]
    assert "client.py" in recommendation.description
    assert recommendation.supporting_evidence
    assert recommendation.validation_steps
    assert recommendation.confidence_score <= 1.0


def test_duplicate_result_is_passed_as_structured_historical_evidence():
    duplicate = DuplicateDetectionResult(
        is_duplicate=False, highest_similarity=0.74,
        classification="Related", classification_reason="Related issue found",
        candidate_count=1, evidence_status="available",
        thresholds={"duplicate": 0.82, "related": 0.62},
        ranked_matches=[DuplicateMatch(
            defect_id="d-1", source_repo="sample/repo", original_issue_id="ISSUE-1",
            title="Upstream request timeout", similarity_score=0.74,
            resolution="Adjusted upstream timeout after measuring service latency.",
            match_type="related",
        )],
    )
    result = RemediationAgent().analyze(_triage(), _logs(), _root(), [], duplicate)
    assert [r.original_issue_id for r in result.historical_references] == ["ISSUE-1"]
    assert result.suggested_fixes[0].category == "historical_reference"
    assert result.suggested_fixes[0].verification_status == "unverified"
    assert result.verified_fixes == []


def test_duplicate_new_classification_does_not_reuse_weak_historical_resolutions():
    duplicate = DuplicateDetectionResult(
        is_duplicate=False, highest_similarity=0.2,
        classification="New", classification_reason="Below threshold",
        candidate_count=1, evidence_status="available",
        ranked_matches=[DuplicateMatch(
            defect_id="d-2", source_repo="sample/repo", original_issue_id="ISSUE-2",
            title="Weak match", similarity_score=0.2, resolution="Unrelated change",
            match_type="weak",
        )],
    )
    result = RemediationAgent().analyze(_triage(), _logs(), _root(), [], duplicate)
    assert result.historical_references == []
    assert not any(x.category == "historical_reference" for x in result.suggested_fixes)


def test_triage_severity_and_priority_drive_urgency():
    agent = RemediationAgent()
    critical = agent.analyze(_triage("critical", "p1"), _logs(), _root(), [])
    low = agent.analyze(_triage("low", "p4"), _logs(), _root(), [])
    assert critical.suggested_fixes[-1].urgency == "immediate"
    assert low.suggested_fixes[-1].urgency == "low"


def test_missing_logs_produce_cautious_recommendation_and_no_fake_patch():
    logs = LogAnalysisResult(
        has_stack_trace=False, exception_type=None, error_message=None,
        stack_frames=[], suspect_files=[], technical_evidence=[],
    )
    result = RemediationAgent().analyze(_triage(), logs, _root(), [])
    recommendation = result.suggested_fixes[-1]
    assert recommendation.diff_snippet is None
    assert recommendation.verification_status == "unverified"
    assert any("stack trace" in step.lower() or "failure location" in risk.lower()
               for step in recommendation.validation_steps
               for risk in recommendation.risk_limitations)
    assert result.verified_fixes == []


def test_confidence_is_bounded_and_malformed_historical_scores_are_safe():
    malformed = [{"defect_id": "d-nan", "source_repo": "repo",
                  "original_issue_id": "NAN", "title": "bad score",
                  "similarity_score": math.nan, "resolution": "Historical note."}]
    result = RemediationAgent().analyze(_triage(), _logs(), _root(), malformed)
    for item in result.suggested_fixes:
        assert 0.0 <= item.confidence_score <= 1.0
    assert all(ref.similarity_score == 0.0 for ref in result.historical_references)
    assert result.verified_fixes == []


def test_old_remediation_call_signature_remains_supported():
    result = RemediationAgent().analyze(_triage(), _logs(), _root(), [])
    assert result.suggested_fixes
    assert result.rationale


def test_orchestrator_passes_structured_duplicate_result_into_remediation():
    from types import SimpleNamespace
    from bugdiag.agents.orchestrator import AgentOrchestrator

    duplicate_result = DuplicateDetectionResult(
        is_duplicate=False, highest_similarity=0.7,
        classification="Related", classification_reason="Related candidate",
        candidate_count=1, evidence_status="available",
        thresholds={"duplicate": 0.82, "related": 0.62},
        ranked_matches=[DuplicateMatch(
            defect_id="d-3", source_repo="repo", original_issue_id="ISSUE-3",
            title="Related failure", similarity_score=0.7, match_type="related",
        )],
    )
    captured = {}

    class SubmissionRepo:
        def get_by_id(self, _):
            return SimpleNamespace(
                title="API timeout", description="Upstream request intermittently times out.",
                error_logs="", attachments=[], analysis_context=None, stack_trace="",
                programming_language="Python", framework=None, severity="high", priority="p1",
                reproduction_steps=None, environment_info=None, expected_behavior=None,
                actual_behavior=None,
            )
        def update_status(self, *_):
            pass

    class DiagnosisRepo:
        def log_agent_execution(self, **_):
            pass
        def create_or_update_report(self, **kwargs):
            return SimpleNamespace(**kwargs)

    class Retriever:
        def search(self, **_):
            return [{"defect_id": "d-3", "source_repo": "repo", "original_issue_id": "ISSUE-3",
                     "title": "Related failure", "similarity_score": 0.7}]

    class Triage:
        def analyze(self, **_):
            return _triage()
    class Logs:
        def analyze(self, **_):
            return _logs()
    class Root:
        def analyze(self, **_):
            return _root()
    class LLM:
        def refine_root_cause(self, *args):
            return args[3]
    class Duplicate:
        def analyze(self, *_args, **_kwargs):
            return duplicate_result
    class Remediation:
        def analyze(self, **kwargs):
            captured.update(kwargs)
            return RemediationAgent().analyze(**kwargs)

    orchestrator = object.__new__(AgentOrchestrator)
    orchestrator.submission_repo = SubmissionRepo()
    orchestrator.diagnosis_repo = DiagnosisRepo()
    orchestrator.retriever = Retriever()
    orchestrator.triage_agent = Triage()
    orchestrator.log_analysis_agent = Logs()
    orchestrator.root_cause_agent = Root()
    orchestrator.llm = LLM()
    orchestrator.duplicate_agent = Duplicate()
    orchestrator.remediation_agent = Remediation()

    report = orchestrator.run_pipeline("submission-1")
    assert report.status == "completed"
    assert captured["duplicate_detection"] is duplicate_result
    assert captured["duplicate_detection"].classification == "Related"
