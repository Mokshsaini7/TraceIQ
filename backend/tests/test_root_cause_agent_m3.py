from bugdiag.agents.root_cause_agent import RootCauseAgent
from bugdiag.schemas.agent import TriageResult, LogAnalysisResult


def _triage():
    return TriageResult(
        category="Network", severity="high", priority="p1",
        programming_language="Python", affected_component="API Gateway",
        confidence_score=0.8, completeness_score=0.75
    )


def test_root_cause_returns_ranked_hypothesis_and_separated_evidence():
    logs = LogAnalysisResult(
        has_stack_trace=True, exception_type="TimeoutError",
        error_message="HTTPS request timed out",
        stack_frames=[{"file": "client.py", "line": 42, "function": "send"}],
        suspect_files=["client.py"], technical_evidence=["timeout while sending"],
        failure_point={"file": "client.py", "method": "send", "line": 42},
        confidence_score=0.9
    )
    matches = [{
        "defect_id": "d-1", "source_repo": "example/project",
        "original_issue_id": "EX-12", "title": "HTTP request timeout",
        "description": "Client requests time out under load.",
        "resolution": "Adjusted request timeout and connection reuse.",
        "similarity_score": 0.82, "source_url": "https://example.invalid/EX-12"
    }]
    result = RootCauseAgent().analyze(
        "API request hangs", "Requests to the upstream service intermittently time out.", _triage(), logs, matches
    )
    assert result.hypotheses
    primary = result.hypotheses[0]
    assert primary.rank == 1
    assert primary.confidence == result.confidence
    assert primary.confidence_level in {"Very Low", "Low", "Moderate", "High", "Very High"}
    assert "EX-12" in primary.historical_reference_ids
    assert result.historical_evidence
    assert result.retrieval_summary["knowledge_base_used"] is True
    assert primary.missing_evidence == []


def test_root_cause_explicitly_reports_no_historical_evidence_and_missing_logs():
    logs = LogAnalysisResult(
        has_stack_trace=False, exception_type=None, error_message=None,
        stack_frames=[], suspect_files=[], technical_evidence=[]
    )
    result = RootCauseAgent().analyze(
        "Unexpected failure", "The application sometimes fails.", _triage(), logs, []
    )
    assert result.retrieval_summary["knowledge_base_used"] is False
    assert result.missing_evidence
    assert result.limitations
    assert result.confidence <= 0.4
    assert result.hypotheses[0].historical_reference_ids == []


def test_root_cause_adds_ranked_alternative_for_distinct_exception_signal():
    logs = LogAnalysisResult(
        has_stack_trace=True,
        exception_type="TimeoutError",
        error_message="HTTPS request timed out",
        stack_frames=[{"file": "client.py", "line": 42, "function": "send"}],
        suspect_files=["client.py"],
        technical_evidence=["timeout while sending"],
        failure_point={"file": "client.py", "method": "send", "line": 42},
        confidence_score=0.9,
    )
    triage = _triage()
    triage.category = "Memory"
    result = RootCauseAgent().analyze(
        "API request hangs",
        "Requests to the upstream service intermittently time out under load.",
        triage,
        logs,
        [],
    )
    assert len(result.hypotheses) == 2
    assert [item.rank for item in result.hypotheses] == [1, 2]
    assert result.hypotheses[0].confidence >= result.hypotheses[1].confidence
    assert result.identified_root_cause == result.hypotheses[0].title


def test_root_cause_handles_malformed_historical_similarity_score():
    logs = LogAnalysisResult(
        has_stack_trace=False,
        exception_type=None,
        error_message=None,
        stack_frames=[],
        suspect_files=[],
        technical_evidence=[],
    )
    result = RootCauseAgent().analyze(
        "Unexpected failure",
        "The application sometimes fails while processing a request.",
        _triage(),
        logs,
        [{"defect_id": "d-2", "original_issue_id": "EX-99", "title": "Old issue", "similarity_score": "not-a-number"}],
    )
    assert result.historical_matches[0].similarity_score == 0.0
    assert result.hypotheses[0].historical_reference_ids == []
