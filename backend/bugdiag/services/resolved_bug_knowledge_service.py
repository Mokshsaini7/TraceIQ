"""Governed promotion of confirmed resolved submissions into the historical KB."""
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from bugdiag.embeddings.factory import get_embedding_model
from bugdiag.ingestion.chunker import DefectChunker
from bugdiag.ingestion.cleaner import clean_text, compute_content_hash, normalize_stack_trace
from bugdiag.models.diagnosis import DiagnosisReport
from bugdiag.models.knowledge_base import (
    DefectChunk, EmbeddingRecord, HistoricalDefect, ResolvedBugCandidate,
)
from bugdiag.models.submission import BugSubmission
from bugdiag.schemas.knowledge_base import ResolvedBugProposal


RESOLVED_STATUSES = {"resolved", "fixed", "closed"}


def _text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        import json
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    return str(value).strip()


def _first_text(data: dict, *keys: str) -> str:
    for key in keys:
        value = data.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
        if isinstance(value, dict):
            for nested in ("summary", "description", "primary_hypothesis", "root_cause", "recommendation", "fix"):
                candidate = value.get(nested)
                if isinstance(candidate, str) and candidate.strip():
                    return candidate.strip()
    return ""


class ResolvedBugKnowledgeService:
    def __init__(self, db: Session):
        self.db = db
        self.chunker = DefectChunker()

    def resolve_and_propose(self, submission_id: str, proposal: ResolvedBugProposal) -> ResolvedBugCandidate:
        """Record the confirmed resolution and queue it for human KB review."""
        submission = self.db.query(BugSubmission).filter(BugSubmission.id == submission_id).first()
        if not submission:
            raise HTTPException(status_code=404, detail="Submission not found")
        if (submission.status or "").strip().lower() in RESOLVED_STATUSES:
            raise HTTPException(status_code=409, detail="Submission is already marked resolved; use the propose endpoint if it has no candidate yet")
        try:
            submission.status = "resolved"
            return self.propose(submission_id, proposal)
        except Exception:
            self.db.rollback()
            raise

    def propose(self, submission_id: str, proposal: ResolvedBugProposal) -> ResolvedBugCandidate:
        submission = self.db.query(BugSubmission).filter(BugSubmission.id == submission_id).first()
        if not submission:
            raise HTTPException(status_code=404, detail="Submission not found")
        if (submission.status or "").strip().lower() not in RESOLVED_STATUSES:
            raise HTTPException(status_code=409, detail="Only submissions marked resolved, fixed, or closed can enter the knowledge-base review queue")
        existing = self.db.query(ResolvedBugCandidate).filter(ResolvedBugCandidate.submission_id == submission_id).first()
        if existing:
            raise HTTPException(status_code=409, detail=f"A knowledge-base candidate already exists with status '{existing.approval_status}'")

        error_info = clean_text(proposal.error_information or submission.stack_trace or submission.error_logs or "")
        if len(error_info) < 3:
            raise HTTPException(status_code=422, detail="Error information (stack trace or error logs) is required")
        description = clean_text(submission.description or "")
        title = clean_text(submission.title or "")
        if len(description) < 10 or len(title) < 3:
            raise HTTPException(status_code=422, detail="A meaningful bug title and description are required")

        candidate = ResolvedBugCandidate(
            submission_id=submission.id,
            title=title,
            description=description,
            error_information=error_info,
            component=proposal.component.strip(),
            severity=submission.severity,
            priority=submission.priority,
            root_cause=proposal.root_cause.strip(),
            resolution=proposal.resolution.strip(),
            confirmed_fix=proposal.confirmed_fix.strip(),
            resolution_status="resolved",
            source=proposal.source.strip(),
            approval_status="pending",
        )
        self.db.add(candidate)
        self.db.commit()
        self.db.refresh(candidate)
        return candidate

    def propose_from_existing_diagnosis(self, submission_id: str) -> ResolvedBugCandidate:
        """Create a review candidate from available diagnosis data; confirmed fix still must be supplied by reviewer."""
        submission = self.db.query(BugSubmission).filter(BugSubmission.id == submission_id).first()
        if not submission:
            raise HTTPException(status_code=404, detail="Submission not found")
        report = self.db.query(DiagnosisReport).filter(DiagnosisReport.submission_id == submission_id).first()
        if not report:
            raise HTTPException(status_code=409, detail="A diagnosis report is required before proposing a resolved bug")
        root = report.root_cause_result if isinstance(report.root_cause_result, dict) else {}
        remediation = report.remediation_result if isinstance(report.remediation_result, dict) else {}
        log_result = report.log_analysis_result if isinstance(report.log_analysis_result, dict) else {}
        component = _first_text(root, "affected_component", "component") or _first_text(log_result, "affected_component", "component")
        root_cause = _first_text(root, "primary_hypothesis", "root_cause", "summary", "description")
        resolution = _first_text(remediation, "recommendation", "resolution", "fix", "summary")
        if not component or not root_cause or not resolution:
            raise HTTPException(status_code=422, detail="Diagnosis does not contain enough component, root-cause, and remediation information; submit a complete proposal instead")
        raise HTTPException(status_code=422, detail="Diagnosis can prefill context, but a human must provide confirmed_fix details through the proposal endpoint before review")

    def list_candidates(self, approval_status: Optional[str] = None):
        query = self.db.query(ResolvedBugCandidate)
        if approval_status:
            query = query.filter(ResolvedBugCandidate.approval_status == approval_status)
        return query.order_by(ResolvedBugCandidate.created_at.desc()).all()

    def approve(self, candidate_id: str, notes: Optional[str] = None) -> ResolvedBugCandidate:
        candidate = self.db.query(ResolvedBugCandidate).filter(ResolvedBugCandidate.id == candidate_id).with_for_update().first()
        if not candidate:
            raise HTTPException(status_code=404, detail="Candidate not found")
        if candidate.approval_status == "approved":
            return candidate
        if candidate.approval_status != "pending":
            raise HTTPException(status_code=409, detail="Only pending candidates can be approved")
        required = [candidate.title, candidate.description, candidate.error_information, candidate.component,
                    candidate.root_cause, candidate.resolution, candidate.confirmed_fix]
        if any(not value or len(value.strip()) < 3 for value in required):
            raise HTTPException(status_code=422, detail="Candidate is incomplete and cannot be indexed")

        issue_id = f"TRACEIQ-{candidate.submission_id}"
        content_hash = compute_content_hash(candidate.source, issue_id, candidate.title, candidate.description + candidate.confirmed_fix)
        duplicate = self.db.query(HistoricalDefect).filter(
            (HistoricalDefect.content_hash == content_hash) |
            ((HistoricalDefect.source_repo == candidate.source) & (HistoricalDefect.original_issue_id == issue_id))
        ).first()
        if duplicate:
            raise HTTPException(status_code=409, detail="An equivalent defect already exists in the historical knowledge base")

        embedding_model = get_embedding_model()
        # Store source + resolution evidence in one chunk so all diagnosis agents can retrieve it.
        full_text = (
            f"Resolved platform defect: {candidate.title}\n"
            f"Description: {candidate.description}\n"
            f"Component: {candidate.component}\n"
            f"Severity: {candidate.severity or 'unknown'}\nPriority: {candidate.priority or 'unknown'}\n"
            f"Error information: {candidate.error_information}\n"
            f"Root cause: {candidate.root_cause}\nResolution: {candidate.resolution}\n"
            f"Confirmed fix: {candidate.confirmed_fix}"
        )
        vector = embedding_model.encode_text(full_text)
        if len(vector) != 384:
            raise HTTPException(status_code=500, detail=f"Embedding dimension mismatch: expected 384, received {len(vector)}")

        defect = HistoricalDefect(
            id=str(uuid.uuid4()), dataset_id=None, source_repo=candidate.source,
            original_issue_id=issue_id, title=candidate.title,
            description=candidate.description, stack_trace=candidate.error_information,
            comments=f"Root cause: {candidate.root_cause}\nConfirmed fix: {candidate.confirmed_fix}",
            resolution=candidate.resolution, status="RESOLVED", programming_language=None,
            source_url=None, content_hash=content_hash,
            original_created_at=None, original_updated_at=datetime.now(timezone.utc),
            component=candidate.component, severity=candidate.severity, priority=candidate.priority,
            root_cause=candidate.root_cause, resolution_status="confirmed",
            source_type="resolved_submission", confirmed_fix=candidate.confirmed_fix,
        )
        chunk = DefectChunk(
            id=str(uuid.uuid4()), defect_id=defect.id, chunk_index=0,
            chunk_type="resolved_fix", content=full_text, token_count=len(full_text.split()),
        )
        embedding = EmbeddingRecord(
            id=str(uuid.uuid4()), chunk_id=chunk.id, model_name=embedding_model.model_name,
            dimension=384, vector=vector,
        )
        try:
            self.db.add(defect)
            self.db.add(chunk)
            self.db.add(embedding)
            candidate.approval_status = "approved"
            candidate.review_notes = notes
            candidate.approved_defect_id = defect.id
            candidate.approved_at = datetime.now(timezone.utc)
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise
        self.db.refresh(candidate)
        return candidate

    def reject(self, candidate_id: str, notes: Optional[str] = None) -> ResolvedBugCandidate:
        candidate = self.db.query(ResolvedBugCandidate).filter(ResolvedBugCandidate.id == candidate_id).first()
        if not candidate:
            raise HTTPException(status_code=404, detail="Candidate not found")
        if candidate.approval_status != "pending":
            raise HTTPException(status_code=409, detail="Only pending candidates can be rejected")
        candidate.approval_status = "rejected"
        candidate.review_notes = notes
        self.db.commit()
        self.db.refresh(candidate)
        return candidate
