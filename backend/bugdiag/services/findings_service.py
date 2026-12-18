"""Build unified Phase 4 findings from persisted agent outputs only."""
from typing import Any, Dict, List, Optional
from bugdiag.models.diagnosis import DiagnosisReport
from bugdiag.models.submission import BugSubmission
from bugdiag.schemas.findings import EvidenceItem, UnifiedFindingsResponse

_AGENT_FIELDS = {
    "triage": "triage_result",
    "log_analysis": "log_analysis_result",
    "root_cause": "root_cause_result",
    "duplicate_detection": "duplicate_detection_result",
    "remediation": "remediation_result",
}


def _as_dict(value: Any) -> Optional[Dict[str, Any]]:
    if value is None:
        return None
    if isinstance(value, dict):
        return value
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    return None


def build_unified_findings(report: DiagnosisReport, submission: BugSubmission) -> UnifiedFindingsResponse:
    """Aggregate persisted results without rerunning agents or retrieval."""
    outputs = {name: _as_dict(getattr(report, field, None)) for name, field in _AGENT_FIELDS.items()}
    present = [name for name, value in outputs.items() if value is not None]
    missing = [name.replace("_", " ").title() for name, value in outputs.items() if value is None]

    if len(present) == len(_AGENT_FIELDS):
        status = "completed"
    elif present:
        status = "partial"
    elif report.status == "processing":
        status = "pending"
    else:
        status = "failed"

    agent_statuses = {
        name: ("completed" if outputs[name] is not None else
               "pending" if report.status == "processing" else "failed")
        for name in _AGENT_FIELDS
    }
    triage = outputs["triage"] or {}
    log = outputs["log_analysis"] or {}
    root = outputs["root_cause"] or {}
    duplicate = outputs["duplicate_detection"] or {}
    remediation = outputs["remediation"] or {}

    limitations: List[str] = []
    for name, result in outputs.items():
        if not result:
            continue
        values = result.get("limitations") or result.get("risk_limitations") or []
        if isinstance(values, list):
            limitations.extend(f"{name.replace('_', ' ').title()}: {item}" for item in values if item)
        if name == "root_cause":
            limitations.extend(f"Root Cause: {item}" for item in result.get("missing_evidence", []) if item)
        if name == "triage":
            limitations.extend(f"Triage missing information: {item}" for item in result.get("missing_information", []) if item)
    if report.error_message:
        limitations.append(f"Pipeline execution issue: {report.error_message}")
    if missing:
        limitations.append("Incomplete agent outputs: " + ", ".join(missing))
    # Preserve order while removing repeated limitation text.
    limitations = list(dict.fromkeys(limitations))

    evidence: List[EvidenceItem] = []
    for item in (triage.get("reasoning") or {}).get("evidence", []):
        evidence.append(EvidenceItem(originating_agent="TriageAgent", description=str(item)))
    for item in log.get("technical_evidence", []):
        evidence.append(EvidenceItem(originating_agent="LogAnalysisAgent", description=str(item)))
    for item in root.get("supporting_evidence", []):
        evidence.append(EvidenceItem(originating_agent="RootCauseAgent", description=str(item)))
    for hypothesis in root.get("hypotheses", []):
        for item in hypothesis.get("supporting_evidence", []):
            evidence.append(EvidenceItem(
                originating_agent="RootCauseAgent", description=str(item),
                related_hypothesis=hypothesis.get("title"),
                historical_reference=", ".join(hypothesis.get("historical_reference_ids", [])) or None,
            ))
    matches = duplicate.get("ranked_matches") or duplicate.get("potential_duplicates") or []
    for match in matches:
        evidence.append(EvidenceItem(
            originating_agent="DuplicateDetectionAgent",
            description=match.get("match_explanation") or match.get("title") or "Historical candidate returned by retrieval.",
            historical_reference=match.get("defect_id"),
        ))
    for fix in remediation.get("suggested_fixes", []):
        for item in fix.get("supporting_evidence", []):
            evidence.append(EvidenceItem(
                originating_agent="RemediationAgent", description=str(item),
                related_recommendation=fix.get("title"),
                historical_reference=", ".join(fix.get("historical_source_references", [])) or fix.get("source_defect_id"),
            ))

    identified_cause = root.get("identified_root_cause")
    summary_text = root.get("explanation") or ("Agent findings are available, but no root cause was established." if present else "Diagnosis has not produced agent findings.")
    return UnifiedFindingsResponse(
        report_id=report.id, submission_id=submission.id, title=submission.title,
        submitted_at=submission.created_at, updated_at=report.updated_at,
        overall_status=status, original_report_status=report.status,
        reporter_severity=submission.severity, reporter_priority=submission.priority,
        executive_summary={
            "diagnosis_status": status,
            "severity": triage.get("severity") or submission.severity,
            "priority": triage.get("priority") or submission.priority,
            "affected_component": triage.get("affected_component"),
            "programming_language": triage.get("programming_language") or submission.programming_language,
            "framework": triage.get("framework") or submission.framework,
            "main_root_cause": identified_cause,
            "summary": summary_text,
            "confidence_score": report.overall_confidence,
            "confidence_label": "Evidence coverage score; not a calibrated probability.",
        },
        agent_statuses=agent_statuses,
        triage_findings=outputs["triage"], log_analysis_findings=outputs["log_analysis"],
        root_cause_findings=outputs["root_cause"], duplicate_findings=outputs["duplicate_detection"],
        remediation_findings=outputs["remediation"], evidence=evidence,
        missing_sections=missing, limitations=limitations, error_message=report.error_message,
        overall_evidence_confidence=report.overall_confidence,
    )
