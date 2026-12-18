"""Human-reviewed promotion of confirmed resolved bugs into the RAG knowledge base."""
from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session
from bugdiag.database.session import get_db
from bugdiag.schemas.knowledge_base import ResolvedBugProposal, ResolvedBugReview, ResolvedBugCandidateResponse
from bugdiag.services.resolved_bug_knowledge_service import ResolvedBugKnowledgeService

router = APIRouter(prefix="/knowledge-base/resolved-bugs", tags=["Resolved Bug Knowledge Growth"])

@router.post("/{submission_id}/resolve-and-propose", response_model=ResolvedBugCandidateResponse, status_code=status.HTTP_201_CREATED)
def resolve_and_propose_bug(submission_id: str, payload: ResolvedBugProposal, db: Session = Depends(get_db)):
    return ResolvedBugKnowledgeService(db).resolve_and_propose(submission_id, payload)

@router.post("/{submission_id}/propose", response_model=ResolvedBugCandidateResponse, status_code=status.HTTP_201_CREATED)
def propose_resolved_bug(submission_id: str, payload: ResolvedBugProposal, db: Session = Depends(get_db)):
    return ResolvedBugKnowledgeService(db).propose(submission_id, payload)

@router.get("/candidates", response_model=List[ResolvedBugCandidateResponse])
def list_resolved_bug_candidates(approval_status: Optional[str] = Query(None, pattern="^(pending|approved|rejected)$"), db: Session = Depends(get_db)):
    return ResolvedBugKnowledgeService(db).list_candidates(approval_status)

@router.post("/candidates/{candidate_id}/approve", response_model=ResolvedBugCandidateResponse)
def approve_resolved_bug(candidate_id: str, payload: ResolvedBugReview, db: Session = Depends(get_db)):
    return ResolvedBugKnowledgeService(db).approve(candidate_id, payload.notes)

@router.post("/candidates/{candidate_id}/reject", response_model=ResolvedBugCandidateResponse)
def reject_resolved_bug(candidate_id: str, payload: ResolvedBugReview, db: Session = Depends(get_db)):
    return ResolvedBugKnowledgeService(db).reject(candidate_id, payload.notes)
