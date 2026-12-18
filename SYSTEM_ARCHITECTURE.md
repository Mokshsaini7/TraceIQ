# TraceIQ System Architecture

The current, implementation-accurate architecture and request flow are maintained in [`docs/SYSTEM_ARCHITECTURE.md`](docs/SYSTEM_ARCHITECTURE.md). This root document intentionally points to the canonical architecture to avoid duplicate diagrams drifting apart.


## Root Cause Agent (Milestone 3)
The Root Cause Agent consumes the Triage Agent and Log Analysis Agent outputs, enriches its retrieval query with the affected component, severity, priority, exception, extracted message, failure point, and parsed code path, and queries the existing hybrid retrieval layer (dense semantic search + BM25/RRF). It returns ranked hypothesis records with evidence provenance, historical references, agent reasoning, missing evidence, and limitations. The current baseline produces a conservative primary hypothesis and an evidence-coverage score; this score is not a calibrated probability. Retrieved historical resolutions are supporting context, not proof of the submitted bug's cause.

## Milestone 3 Phase 4 — Unified Structured Findings

The existing `DiagnosisReport` remains the persisted source of truth for the five agent JSON outputs. Phase 4 exposes a read-time unified projection through `GET /api/v1/diagnosis/{submission_id}/findings`; it does not duplicate retrieval or persist a second report copy. The projection includes report metadata, executive summary, per-agent statuses, original findings, consolidated evidence attribution, missing sections, and limitations. When a later pipeline stage fails, the orchestrator preserves outputs from stages already completed and marks the report `partial`; it does not invent outputs or attempt unsafe fallback findings. See `docs/MILESTONE_3_PHASE_4_STRUCTURED_FINDINGS.md`.
