# Milestone 3 — Phase 1: Root Cause Agent

## Scope
Phase 1 strengthens the existing Root Cause Agent while preserving the existing orchestrator, retrieval service, Pydantic result contracts, diagnosis persistence, and React findings page.

## Implemented behavior
- Consumes triage and log-analysis results plus the orchestrator's single hybrid-RAG result set.
- Produces a ranked primary hypothesis and, when a distinct exception signal supports another mechanism, an alternative hypothesis.
- Keeps submission-derived evidence, retrieved historical evidence, and agent reasoning in separate fields.
- Links historical issue IDs only when the retrieved record has a relevance score of at least 0.35.
- Reports missing evidence and limitations explicitly.
- Uses a bounded evidence-coverage score, capped at 0.80. This is not a calibrated probability.
- Safely normalizes malformed, non-finite, and out-of-range similarity values.

## Retrieval and orchestration
The orchestrator continues to retrieve once using the combined bug context and passes that shared result set to Root Cause, Duplicate Detection, and Remediation. Root Cause does not perform a second retrieval.

## Compatibility
The existing `RootCauseResult` fields remain intact. New ranked hypotheses use the existing `RootCauseHypothesis` schema. Older reports remain parseable because the additional collection fields have defaults and the UI already treats the new fields as optional.

## Verification
See `MILESTONE_3_STATUS.md` and `MILESTONE_3_PHASE_1_TEST_REPORT.md` for actual command results from the current build environment.
