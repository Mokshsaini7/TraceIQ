"""Tests for review-gated resolved-bug ingestion into the shared RAG corpus."""
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi import HTTPException

from bugdiag.database.session import Base
from bugdiag.models import BugSubmission, HistoricalDefect, DefectChunk, EmbeddingRecord, ResolvedBugCandidate
from bugdiag.schemas.knowledge_base import ResolvedBugProposal
from bugdiag.services import resolved_bug_knowledge_service as service_module
from bugdiag.services.resolved_bug_knowledge_service import ResolvedBugKnowledgeService
from bugdiag.retrieval.hybrid import HybridRetriever


class FakeEmbedding:
    model_name = "test-model-384"
    dimension = 384
    using_fallback = False
    def encode_text(self, text):
        # Deterministic normalized vector suitable for exercising persistence.
        return [1.0] + [0.0] * 383


@pytest.fixture

def db(monkeypatch):
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    monkeypatch.setattr(service_module, "get_embedding_model", lambda: FakeEmbedding())
    session = Session()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def make_submission(db, status="resolved"):
    item = BugSubmission(
        title="Checkout NullPointerException when profile is absent",
        description="Checkout crashes when an optional customer profile is missing during order submission.",
        stack_trace="java.lang.NullPointerException at CheckoutService.submit(CheckoutService.java:42)",
        error_logs="NullPointerException: profile was null",
        severity="high", priority="p1", status=status,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def proposal():
    return ResolvedBugProposal(
        component="checkout-service",
        root_cause="The checkout handler dereferenced a nullable customer profile without checking it.",
        resolution="The handler now validates the profile and returns a controlled validation response.",
        confirmed_fix="Merged and deployed the null guard with a regression test covering profile-less checkout requests.",
    )


def test_resolved_bug_requires_resolved_status_and_human_approval(db):
    service = ResolvedBugKnowledgeService(db)
    open_bug = make_submission(db, "analyzed")
    with pytest.raises(HTTPException) as exc:
        service.propose(open_bug.id, proposal())
    assert exc.value.status_code == 409

    resolved = make_submission(db)
    candidate = service.propose(resolved.id, proposal())
    assert candidate.approval_status == "pending"
    assert db.query(HistoricalDefect).count() == 0

    approved = service.approve(candidate.id, "Confirmed against deployed fix and regression test.")
    assert approved.approval_status == "approved"
    assert approved.approved_defect_id
    assert db.query(HistoricalDefect).count() == 1
    assert db.query(DefectChunk).count() == 1
    assert db.query(EmbeddingRecord).count() == 1


def test_approved_resolved_bug_is_available_to_existing_retrieval(db):
    service = ResolvedBugKnowledgeService(db)
    resolved = make_submission(db)
    candidate = service.propose(resolved.id, proposal())
    service.approve(candidate.id)

    results = HybridRetriever(db).search(
        "checkout NullPointerException nullable customer profile", method="bm25", top_k=5
    )
    assert results
    assert results[0]["original_issue_id"] == f"TRACEIQ-{resolved.id}"
    assert results[0]["component"] == "checkout-service"
    assert "Confirmed fix" in results[0]["matched_chunk"]


def test_duplicate_candidate_and_rejected_candidate_are_not_indexed(db):
    service = ResolvedBugKnowledgeService(db)
    resolved = make_submission(db)
    candidate = service.propose(resolved.id, proposal())
    with pytest.raises(HTTPException) as exc:
        service.propose(resolved.id, proposal())
    assert exc.value.status_code == 409
    rejected = service.reject(candidate.id, "Fix evidence needs more detail.")
    assert rejected.approval_status == "rejected"
    assert db.query(HistoricalDefect).count() == 0
    assert db.query(EmbeddingRecord).count() == 0


def test_resolve_and_propose_records_resolution_then_queues_for_review(db):
    service = ResolvedBugKnowledgeService(db)
    submission = make_submission(db, "analyzed")
    candidate = service.resolve_and_propose(submission.id, proposal())
    db.refresh(submission)
    assert submission.status == "resolved"
    assert candidate.approval_status == "pending"
    assert db.query(HistoricalDefect).count() == 0
