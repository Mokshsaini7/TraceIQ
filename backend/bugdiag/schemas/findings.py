"""Unified, backward-compatible structured findings contract for Phase 4."""
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

DiagnosisStatus = Literal["completed", "partial", "failed", "pending"]


class EvidenceItem(BaseModel):
    originating_agent: str
    description: str
    related_hypothesis: Optional[str] = None
    related_recommendation: Optional[str] = None
    historical_reference: Optional[str] = None


class UnifiedFindingsResponse(BaseModel):
    schema_version: str = "1.0"
    report_id: str
    submission_id: str
    title: str
    submitted_at: datetime
    updated_at: datetime
    overall_status: DiagnosisStatus
    original_report_status: str
    reporter_severity: Optional[str] = None
    reporter_priority: Optional[str] = None
    executive_summary: Dict[str, Any] = Field(default_factory=dict)
    agent_statuses: Dict[str, DiagnosisStatus] = Field(default_factory=dict)
    triage_findings: Optional[Dict[str, Any]] = None
    log_analysis_findings: Optional[Dict[str, Any]] = None
    root_cause_findings: Optional[Dict[str, Any]] = None
    duplicate_findings: Optional[Dict[str, Any]] = None
    remediation_findings: Optional[Dict[str, Any]] = None
    evidence: List[EvidenceItem] = Field(default_factory=list)
    missing_sections: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    error_message: Optional[str] = None
    overall_evidence_confidence: float = Field(0.0, ge=0.0, le=1.0)
