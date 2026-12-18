# Milestone 3 — Phase 3: Evidence-Grounded Remediation Agent

**Implementation status:** Implemented in this source snapshot.  
**Backend verification:** Passed.  
**Frontend production build:** Not verified in this execution environment because npm dependency installation could not complete.  
**Phase 4:** Not started.

## Scope

Phase 3 upgrades the existing Remediation Agent in place. The existing five-agent orchestration, shared hybrid retrieval, persisted diagnosis report, and TraceIQ frontend theme are retained.

## Implementation

### Evidence inputs

The Remediation Agent now consumes:

- Ranked root-cause hypotheses, including technical cause, affected component, confidence, evidence, missing evidence, and failure point.
- Duplicate Detection Agent output, including classification, ranked matches, match type, source IDs, similarity relevance indicators, and recorded resolutions.
- Triage severity, priority, category, programming language, and affected component.
- Log-analysis exception, message, stack frames, suspect files, and parsed failure point.

The orchestrator passes the structured `duplicate_detection` result into remediation. This uses the same hybrid retrieval candidates already fetched for the diagnosis; remediation does not run another retrieval.

### Recommendation behavior

Each ranked hypothesis can produce a targeted recommendation. Recommendations include:

- Category, affected files/modules, and related hypothesis.
- Supporting technical evidence.
- Relevant historical source IDs.
- Evidence-coverage confidence score bounded to 0–1.
- Practical reproduction, unit, integration, and regression validation steps.
- Risk and missing-evidence limitations.
- Triage-derived urgency.
- Explicit verification status.

When no structured duplicate result is available, the old four-argument `analyze(...)` call remains supported. In the normal orchestrated path, historical resolution notes are included only for Duplicate/Related classifications and matches meeting the configured related threshold. Weak/New/Insufficient Evidence results are not promoted as relevant historical resolutions.

### Verification safeguards

- `verified_fixes` remains empty because this pipeline does not apply patches or independently execute validation for a suggested patch.
- Historical resolution text is labelled as source-dataset evidence, not a verified patch.
- Generated suggestions are labelled unverified.
- No diff is fabricated when code-level evidence is insufficient.
- Confidence is an evidence-coverage indicator, not a calibrated probability.
- Missing stack frames, failure points, or error details lower confidence and are called out as limitations.

### Backward compatibility

Existing fields remain available: `verified_fixes`, `suggested_fixes`, `rationale`, `historical_references`, `title`, `description`, `diff_snippet`, `is_verified_from_history`, and `source_defect_id`.

New Pydantic fields have defaults. Frontend TypeScript additions are optional so older persisted reports can still be rendered.

## Files changed

- `backend/bugdiag/agents/remediation_agent.py`
- `backend/bugdiag/agents/orchestrator.py`
- `backend/bugdiag/schemas/agent.py`
- `frontend/src/types/index.ts`
- `frontend/src/pages/SubmissionDetailsPage.tsx`
- `backend/tests/test_remediation_agent_m3.py`

## Automated tests added

`backend/tests/test_remediation_agent_m3.py` covers:

1. Root-cause-specific recommendations and failure-file targeting.
2. Structured duplicate-result integration and historical attribution.
3. Exclusion of weak historical matches for a New classification.
4. Triage-based urgency.
5. Cautious output when logs are missing.
6. Confidence bounds and malformed similarity scores.
7. Backward-compatible legacy function signature.
8. Orchestrator handoff of Duplicate Detection Agent output.

## Verification record

Executed in the project backend directory:

```bash
python -m pytest -q
python -m compileall -q bugdiag tests
```

Result: backend test suite passed; Python compilation passed.

Frontend command attempted:

```bash
npm ci
npm run build
```

`npm ci` timed out while fetching dependencies from the npm registry. A subsequent offline install reported a missing cached package (`yallist@3.1.1`). A build attempt against the incomplete dependency directory failed with missing TypeScript type-definition packages. Therefore the frontend production build is **not verified** here; this is an environment/dependency-install limitation, not a passing build.

## Remaining verification

Run from `TraceIQ/frontend` on a machine with npm registry access:

```powershell
npm ci
npm run build
```

Then run the backend and frontend together and verify a real submission through the browser. Confirm that the Remediation section displays hypothesis links, affected files, confidence, evidence, historical references, validation steps, urgency, and unverified status.

**Phase 3 conclusion:** Backend remediation implementation and automated tests are complete in this snapshot. Full-stack completion remains conditional on a successful frontend production build and browser end-to-end verification. Do not mark Phase 4 started until those checks are completed and Phase 3 is accepted.
