"""Milestone 3 Phase 2 tests for ranked, evidence-aware duplicate detection."""
import math
import pytest
from bugdiag.agents.duplicate_agent import DuplicateDetectionAgent


def candidate(defect_id, score, **extra):
    return {
        "defect_id": defect_id,
        "source_repo": "apache/project",
        "original_issue_id": defect_id,
        "title": f"Historical issue {defect_id}",
        "similarity_score": score,
        "retrieval_method": "hybrid_rrf",
        **extra,
    }


def test_high_similarity_is_duplicate_and_keeps_legacy_boolean():
    result = DuplicateDetectionAgent(0.82, 0.62).analyze([
        candidate("BUG-1", 0.91, resolution="Fixed connection pool lifecycle", source_url="https://example.test/BUG-1"),
        candidate("BUG-2", 0.70),
    ])
    assert result.classification == "Duplicate"
    assert result.is_duplicate is True
    assert result.ranked_matches[0].defect_id == "BUG-1"
    assert result.potential_duplicates[0].defect_id == "BUG-1"
    assert result.ranked_matches[0].resolution == "Fixed connection pool lifecycle"
    assert result.ranked_matches[0].source_url == "https://example.test/BUG-1"


def test_related_classification_does_not_set_duplicate_boolean():
    result = DuplicateDetectionAgent(0.82, 0.62).analyze([candidate("BUG-3", 0.71)])
    assert result.classification == "Related"
    assert result.is_duplicate is False
    assert result.ranked_matches[0].match_type == "related"
    assert result.potential_duplicates == []


def test_low_scores_are_new_relative_to_current_index():
    result = DuplicateDetectionAgent(0.82, 0.62).analyze([candidate("BUG-4", 0.21)])
    assert result.classification == "New"
    assert result.evidence_status == "available"
    assert result.ranked_matches[0].match_type == "weak"
    assert "currently indexed" in result.classification_reason


def test_no_candidates_means_insufficient_evidence_not_new():
    result = DuplicateDetectionAgent().analyze([])
    assert result.classification == "Insufficient Evidence"
    assert result.is_duplicate is False
    assert result.evidence_status == "no_candidates"


def test_invalid_candidates_are_ignored_and_reported():
    result = DuplicateDetectionAgent().analyze([
        candidate("BAD-NAN", math.nan),
        {"defect_id": "MISSING-SCORE", "title": "No score"},
        candidate("GOOD", 0.2),
    ])
    assert result.classification == "New"
    assert result.candidate_count == 1
    assert result.ranked_matches[0].defect_id == "GOOD"


def test_all_invalid_candidates_are_insufficient_evidence():
    result = DuplicateDetectionAgent().analyze([{"defect_id": "bad", "similarity_score": "oops"}])
    assert result.classification == "Insufficient Evidence"
    assert result.evidence_status == "invalid_candidates"


def test_thresholds_must_be_ordered_and_within_unit_interval():
    with pytest.raises(ValueError):
        DuplicateDetectionAgent(0.5, 0.7)
    with pytest.raises(ValueError):
        DuplicateDetectionAgent(1.1, 0.7)


def test_candidates_are_sorted_and_limited():
    result = DuplicateDetectionAgent(0.82, 0.62, max_matches=2).analyze([
        candidate("LOW", 0.1), candidate("HIGH", 0.95), candidate("MID", 0.7)
    ])
    assert [m.defect_id for m in result.ranked_matches] == ["HIGH", "MID"]
    assert result.candidate_count == 3
