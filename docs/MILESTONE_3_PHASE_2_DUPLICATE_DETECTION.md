# TraceIQ — Milestone 3 Phase 2: Duplicate Detection Agent

## Objective
Classify a submitted defect against historical defect records already retrieved by the shared hybrid-RAG pipeline. This phase does not launch a second retrieval pass.

## Implemented
- Four outcomes: `Duplicate`, `Related`, `New`, and `Insufficient Evidence`.
- Configurable `DUPLICATE_THRESHOLD` (default `0.82`), `RELATED_THRESHOLD` (default `0.62`), and `DUPLICATE_MAX_MATCHES` (default `5`).
- Ranked candidates with score, match type, explanation, retrieval method, historical resolution, and source URL where available.
- Safe handling of malformed, missing, NaN, infinite, and out-of-range scores.
- Legacy `is_duplicate`, `highest_similarity`, and `potential_duplicates` fields retained.
- Orchestrator audit log records that duplicate detection reused the shared hybrid-RAG candidate set.
- Findings page and Markdown export updated to show classification, reason, ranked results, historical resolution notes, and source links.

## Classification rules
| Outcome | Rule |
|---|---|
| Duplicate | Highest valid retrieval score is at or above duplicate threshold |
| Related | Highest valid score is at or above related threshold but below duplicate threshold |
| New | Valid candidates exist, but all scores are below related threshold |
| Insufficient Evidence | No candidates were retrieved, or every candidate lacks valid comparison data |

`New` means no relevant match was found in the currently indexed/retrieved knowledge base. It does not prove that no duplicate exists elsewhere. `Duplicate` is a review recommendation, not automatic confirmation.

## Score interpretation
Similarity scores are retrieval relevance indicators, not calibrated probabilities. The current hybrid retriever combines semantic and BM25 evidence where compatible embeddings are available, and safely degrades to lexical retrieval otherwise.

## Files changed
- `backend/bugdiag/agents/duplicate_agent.py`
- `backend/bugdiag/schemas/agent.py`
- `backend/bugdiag/core/config.py`
- `backend/bugdiag/agents/orchestrator.py`
- `backend/bugdiag/api/routes/system.py`
- `backend/.env.example`
- `backend/tests/test_duplicate_agent_m3.py`
- `frontend/src/types/index.ts`
- `frontend/src/pages/SubmissionDetailsPage.tsx`

## Verification
See `MILESTONE_3_PHASE_2_TEST_REPORT.md`. Results must be populated from the actual test/build commands executed in the current environment.

## Windows configuration and run

From PowerShell at the repository root:

```powershell
cd backend
Copy-Item .env.example .env  # only if .env does not already exist
# Edit .env if you want to override the defaults:
# DUPLICATE_THRESHOLD=0.82
# RELATED_THRESHOLD=0.62
# DUPLICATE_MAX_MATCHES=5
python -m pip install -e ".[dev,ml]"
python -m pytest tests/test_duplicate_agent_m3.py -q
python -m pytest -q
```

In a second PowerShell window, start the API from `backend` with `python -m uvicorn bugdiag.main:app --reload`. Start the frontend from `frontend` with `npm ci` followed by `npm run dev`.
