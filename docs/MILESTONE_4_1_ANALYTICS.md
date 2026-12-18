# TraceIQ Milestone 4.1 — Defect Analytics

## Goal
Provide a live analytics module over persisted submitted bugs and the historical defect corpus. The analytics are computed from database records at request time; no mock counts or separate analytics database are introduced.

## Implemented capabilities

- Aggregates submitted bugs by severity, priority, affected component, exception type, normalized error pattern, diagnosis category, duplicate classification, root-cause output, and remediation output.
- Uses persisted intake-agent triage and log-analysis context when a full diagnosis report has not yet been triggered.
- Uses completed diagnosis JSON outputs when available for root cause, duplicate, and remediation analysis.
- Reports recurring values when at least two submitted records share the same normalized value.
- Produces monthly submitted-bug frequency and month-over-month increasing/decreasing/stable direction for components and categories.
- Supports filters for component (contains), severity, priority, exception type (contains), start date, end date, and source scope.
- Includes historical record counts and can scope the analytics to historical records. Historical records are not assigned missing severity, priority, component, exception, or root-cause labels.
- Attempts semantic clustering with the existing SentenceTransformer embedding provider. Clusters are returned only when real transformer embeddings are available. The deterministic hash fallback is explicitly reported as unavailable for semantic clustering.
- Adds a dedicated React analytics page with charts, filters, KPI cards, trend direction, semantic clusters, and remediation summaries.

## API

`GET /api/v1/analytics`

Query parameters:
- `component`: case-insensitive substring match against submitted diagnosis component.
- `severity`: exact severity.
- `priority`: exact priority.
- `exception_type`: case-insensitive substring match.
- `category`: case-insensitive substring match against the triage category.
- `language`: case-insensitive substring match against the detected/submitted programming language.
- `start_date`, `end_date`: inclusive ISO dates (`YYYY-MM-DD`).
- `source`: `all`, `submitted`, or `historical`.
- `include_clusters`: whether to calculate semantic clusters (default `true`).

Response schema version: `1.0`.

Top-level response sections:
- `summary`
- `distributions`
- `recurring_patterns`
- `trends`
- `semantic_clusters`
- `semantic_clustering_status`
- `records`
- `data_notes`

## Data semantics and limitations

- Analytics are computed from `BugSubmission` and `DiagnosisReport`, with `BugAnalysisContext` used as the intake-stage source for triage and log analysis.
- Root cause, duplicate classification, and remediation statistics only include fields present in persisted diagnosis output.
- Historical defect rows have a different schema from submitted bugs. Their missing labels are not inferred and are not mixed into submitted-bug severity/component/exception charts.
- Monthly submitted-bug trends use submission timestamps. Historical issue timestamps are used only for historical date scoping.
- Recurring means a value occurs at least twice; this is a descriptive count, not a predictive score.
- Trend direction compares the latest month to the immediately previous month. It is not a forecast.
- Semantic clustering uses cosine similarity threshold `0.78` and a greedy representative-based grouping strategy. It is an exploratory grouping, not a duplicate verdict. It is skipped if real SentenceTransformer embeddings are unavailable.
- Analytics are calculated on demand. For very large deployments, cache or background aggregation may be considered later.

## Frontend

- Route: `/analytics`
- Sidebar entry: `Defect Analytics`
- Charts: severity, priority, component, exception, monthly frequency, error patterns, root causes, duplicate classification.
- Filters update the analytics request and clear back to the unfiltered view.

## Verification

Added `backend/tests/test_analytics_milestone4.py` covering:
- Analytics response contract and submitted-bug filters.
- Invalid date range validation.
- Historical record scope and no fabricated severity metadata.

Verification in the implementation environment:
- Python compileall: passed.
- Full backend pytest suite: passed (exit code 0).
- Frontend production build: not verified because npm dependency installation could not complete; the environment lacked cached packages and registry access timed out. Run `npm ci` and `npm run build` locally.


## Supplied database snapshot spot-check

A read-only request against the original bundled SQLite database returned:
- 120 submitted bug records.
- 10 historical defect records.
- 32 submitted records with a completed/partial full diagnosis report.
- 98 submitted records with persisted intake or diagnosis fields sufficient for at least root-cause or exception analysis.
- 4 recurring affected-component values and 5 recurring normalized error patterns.
- 32 submitted records with a persisted identified root cause.

Among the 32 full diagnosis reports, 24 identified `Possible null or missing-value access` and 8 retained `Cause not yet established`. The most frequent component values included `PaymentCallback` (24), `ProfileService` (22), and `checkout` (22); 44 submissions had no reliable component label and remain `Unknown`. The most frequent exception type was `java.lang.NullPointerException` (46). These are snapshot observations, not fixed expectations; they change as the database changes.

In this execution environment, `sentence_transformers` is not installed. The endpoint correctly returned `unavailable_fallback_embeddings_not_semantic` rather than claiming semantic clusters from deterministic hash vectors. Install the optional ML dependencies (`pip install -e ".[dev,ml]"` from `backend`) and ensure the configured model is available to enable transformer-based clustering.
