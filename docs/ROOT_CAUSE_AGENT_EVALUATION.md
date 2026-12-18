# Root Cause Agent Evaluation

## Evaluation scope
This report records automated checks run against the uploaded TraceIQ repository after the Root Cause Agent upgrade. It does not claim a measured root-cause accuracy percentage because the current seeded benchmark does not provide a sufficiently labeled, manually verified root-cause ground-truth set for this agent.

## Automated checks

Implementation verification run: **66 backend tests passed** (`pytest -q`), including the 2 new Root Cause Agent Milestone 3 tests and existing API, retrieval, orchestration, Triage Agent, and Log Analysis Agent regressions. The test command exited successfully (0).

- Existing backend regression suite: passed on the implementation environment.
- New Milestone 3 contract tests: verify ranked hypothesis schema, historical evidence references, retrieval summary, missing-evidence handling, and low-evidence confidence behavior.
- Existing Milestone 2 benchmark remains the source for Triage Agent and Log Analysis Agent regression checks; it is not presented as Root Cause Agent accuracy.

## Metrics not yet claimed
Primary root-cause accuracy, Top-3 accuracy, retrieval Precision@K/Recall@K for root-cause labels, MRR against cause labels, and confidence calibration require an evaluation dataset with verified root-cause labels and relevance judgments. These are intentionally not fabricated.

Frontend production build was not run because the uploaded archive does not include installed `frontend/node_modules`; dependencies were not installed in this environment. Run `npm install` followed by `npm run build` on the Windows development machine.

## Current limitations
1. Baseline hypothesis generation is rule-assisted and produces one primary hypothesis.
2. Similarity scores are retrieval relevance indicators, not calibrated probabilities.
3. Historical records without explicit root-cause annotations cannot establish a known cause.
4. Confidence is a deterministic evidence-coverage heuristic capped at 0.80.
5. Live LLM refinement is optional and is not required for deterministic unit tests.

## Recommended next evaluation dataset
Create a held-out dataset with bug ID, input description, triage labels, parsed log fields, manually verified root cause, relevant historical defect IDs, and reviewer notes. Keep the labels separate from prompts and use them only for scoring. Report exact sample counts and confidence calibration only after collecting enough independent examples.
