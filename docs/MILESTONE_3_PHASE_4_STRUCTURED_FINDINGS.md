# TraceIQ — Milestone 3 Phase 4: Structured Findings Display

**Implementation status:** Backend unified findings contract implemented; frontend integration implemented in source; frontend production build and browser validation remain blocked by dependency installation availability.

## Scope and architecture

Phase 4 extends the existing diagnosis report path. It does not create a second agent pipeline or perform additional retrieval. The five persisted agent outputs remain the source of truth:

1. Triage Agent
2. Log Analysis Agent
3. Root Cause Agent
4. Duplicate Detection Agent
5. Remediation Agent

`bugdiag/services/findings_service.py` aggregates the existing JSON outputs into the versioned `UnifiedFindingsResponse`. The aggregation is a read-time projection and does not require a destructive database migration or duplicate storage of the same agent results.

## API

`GET /api/v1/diagnosis/{submission_id}/findings`

Returns:

- schema version and report/submission metadata;
- overall status (`completed`, `partial`, `failed`, or `pending`);
- individual agent statuses;
- executive summary, including reporter-provided severity/priority separately from agent-assigned values;
- the original five agent findings;
- consolidated evidence with originating-agent attribution and existing historical identifiers;
- missing sections, known limitations, and pipeline error details when present.

The existing `GET /api/v1/diagnosis/{submission_id}` response remains unchanged for older clients.

## Partial report behavior

The orchestrator's pipeline exception path now serializes and persists agent results completed before a later stage fails. It records `partial` when at least one result was completed, retains the pipeline error, and leaves absent agent outputs absent. If no agent result was completed, the report remains `failed`.

The unified findings projection derives each agent's state from persisted output presence. An empty duplicate candidate list is still a completed Duplicate Detection result when the agent returned its structured classification; it is not treated as a missing agent result.

This implementation preserves earlier completed results but does not yet resume later agents after a failed prerequisite stage. For example, if retrieval fails, downstream root-cause, duplicate, and remediation stages are not attempted. The report accurately identifies those missing sections rather than inventing outputs.

## Evidence and confidence

Consolidated evidence is copied from actual triage evidence, log technical evidence, root-cause supporting evidence/hypotheses, duplicate candidate explanations, and remediation supporting evidence. Historical references are included only when present in the source agent payload. No new source IDs are generated.

Confidence values remain evidence-coverage indicators and are explicitly labelled as not calibrated probabilities. Historical resolution notes and AI-generated recommendations remain unverified unless independent verification is recorded by the existing remediation schema.

## Frontend

The existing `SubmissionDetailsPage` is extended in place. It retains the current navigation, iOS-inspired dark card styling, tabs, and existing agent sections. The new unified panel shows report status, agent completion states, reporter-versus-agent severity/priority, consolidated evidence, and limitations. Markdown export now includes metadata, all five findings, hypotheses, duplicate matches, recommendations, evidence, missing sections, and limitations, using the same loaded report data.

The project archive did not include the promised reference screenshot. The existing page's source styling was therefore used as the design reference; unrelated pages were not redesigned.

## Persistence and compatibility

No database schema migration is required. Existing JSON report columns remain unchanged. The unified findings response is computed from the stored report and submission records. Legacy reports with missing optional outputs produce partial or failed status and clearly marked missing sections rather than mock values.

## Running the backend

From `TraceIQ/backend`:

```cmd
python -m pip install -e ".[dev]"
python -m pytest -q
python -m compileall -q bugdiag tests
uvicorn bugdiag.main:app --reload
```

The findings endpoint is documented in the FastAPI OpenAPI page at `/docs` while the backend is running.

## Validation status

See `reports/MILESTONE_3_PHASE_4_TEST_REPORT.md` for commands and observed results. Backend regression tests and compilation were executed. Frontend installation/build and browser end-to-end verification remain outstanding because the npm registry request timed out and the offline cache does not contain `yallist@3.1.1`.
