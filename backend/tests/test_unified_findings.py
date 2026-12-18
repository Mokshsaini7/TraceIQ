from datetime import datetime, timezone
from types import SimpleNamespace

from bugdiag.services.findings_service import build_unified_findings


def _objects(**report_values):
    now = datetime.now(timezone.utc)
    values = {
        "id": "report-1", "submission_id": "submission-1", "status": "completed",
        "overall_confidence": 0.42, "error_message": None, "created_at": now, "updated_at": now,
        "triage_result": None, "log_analysis_result": None, "root_cause_result": None,
        "duplicate_detection_result": None, "remediation_result": None,
    }
    values.update(report_values)
    report = SimpleNamespace(**values)
    submission = SimpleNamespace(
        id="submission-1", title="Observed crash", created_at=now,
        severity="high", priority="p1", programming_language="Python", framework="FastAPI",
    )
    return report, submission


def test_unified_findings_preserves_partial_results_and_reporter_values():
    report, submission = _objects(
        triage_result={
            "category": "Runtime", "severity": "medium", "priority": "p2",
            "affected_component": "API", "programming_language": "Python",
            "confidence_score": 0.7,
            "reasoning": {"evidence": ["Observed exception"], "severity_reason": "Limited impact"},
            "missing_information": ["Reproduction environment"],
        },
    )
    result = build_unified_findings(report, submission)
    assert result.overall_status == "partial"
    assert result.reporter_severity == "high"
    assert result.executive_summary["severity"] == "medium"
    assert result.triage_findings["affected_component"] == "API"
    assert result.agent_statuses["triage"] == "completed"
    assert result.agent_statuses["root_cause"] == "failed"
    assert "Root Cause" in result.missing_sections
    assert any(item.originating_agent == "TriageAgent" for item in result.evidence)


def test_empty_duplicate_result_is_completed_not_missing():
    report, submission = _objects(
        duplicate_detection_result={
            "is_duplicate": False, "highest_similarity": 0.0,
            "classification": "Insufficient Evidence", "candidate_count": 0,
            "ranked_matches": [], "potential_duplicates": [],
        }
    )
    result = build_unified_findings(report, submission)
    assert result.overall_status == "partial"
    assert result.agent_statuses["duplicate_detection"] == "completed"
    assert result.duplicate_findings["candidate_count"] == 0
    assert "Duplicate Detection" not in result.missing_sections


def test_no_agent_outputs_on_failed_pipeline_is_failed():
    report, submission = _objects(status="failed", error_message="Retrieval unavailable")
    result = build_unified_findings(report, submission)
    assert result.overall_status == "failed"
    assert all(status == "failed" for status in result.agent_statuses.values())
    assert any("Retrieval unavailable" in item for item in result.limitations)


def test_orchestrator_preserves_completed_intake_agents_when_retrieval_fails():
    from types import SimpleNamespace
    from bugdiag.agents.orchestrator import AgentOrchestrator
    from bugdiag.schemas.agent import TriageResult, TriageReasoning, LogAnalysisResult

    now = datetime.now(timezone.utc)
    submission = SimpleNamespace(
        id="submission-2", title="API failure", description="Request fails during parsing",
        severity="high", priority="p1", programming_language="Python", framework="FastAPI",
        stack_trace="ValueError: bad input", error_logs=None, attachments=[], analysis_context=None,
        reproduction_steps=None, environment_info=None, expected_behavior=None, actual_behavior=None,
    )

    class SubmissionRepo:
        def get_by_id(self, _):
            return submission
        def update_status(self, _, status):
            self.status = status

    class DiagnosisRepo:
        def __init__(self):
            self.logs = []
            self.saved = None
        def log_agent_execution(self, **kwargs):
            self.logs.append(kwargs)
        def create_or_update_report(self, **kwargs):
            self.saved = kwargs
            return SimpleNamespace(**kwargs)

    class Retriever:
        def search(self, **kwargs):
            raise RuntimeError("retrieval backend unavailable")

    orchestrator = AgentOrchestrator.__new__(AgentOrchestrator)
    orchestrator.submission_repo = SubmissionRepo()
    orchestrator.diagnosis_repo = DiagnosisRepo()
    orchestrator.retriever = Retriever()
    orchestrator.triage_agent = SimpleNamespace(analyze=lambda **kwargs: TriageResult(
        category="Runtime", severity="high", priority="p1", affected_component="API",
        programming_language="Python", confidence_score=0.8,
        reasoning=TriageReasoning(evidence=["Input exception"]), completeness_score=0.7,
    ))
    orchestrator.log_analysis_agent = SimpleNamespace(analyze=lambda **kwargs: LogAnalysisResult(
        has_stack_trace=True, exception_type="ValueError", error_message="bad input",
        stack_frames=[], suspect_files=[], technical_evidence=["ValueError in submitted trace"],
    ))

    result = orchestrator.run_pipeline("submission-2")
    assert result.status == "partial"
    assert orchestrator.diagnosis_repo.saved["status"] == "partial"
    assert "triage_result" in orchestrator.diagnosis_repo.saved
    assert "log_analysis_result" in orchestrator.diagnosis_repo.saved
    assert orchestrator.submission_repo.status == "analyzed"
    assert "root_cause_result" not in orchestrator.diagnosis_repo.saved
