# Milestone 4.2 — Continuous Historical Knowledge Base Growth

## Workflow

1. A platform submission is marked `resolved`, `fixed`, or `closed`. The combined resolve-and-propose endpoint can record the resolution and create the review candidate in one transaction.
2. A reviewer proposes it for knowledge-base inclusion with component, root cause, resolution, and confirmed fix details. The bug must also have a title, meaningful description, and stack trace/error log.
3. The proposal enters a `pending` review queue. It is not searchable while pending.
4. A reviewer approves or rejects the candidate. Approval validates the required fields and checks for an existing source/submission ID or matching content hash.
5. Approval creates a `HistoricalDefect`, a resolution-rich `DefectChunk`, and an `EmbeddingRecord` using the configured `get_embedding_model()` instance and model name used by RAG.
6. Existing records are not modified. The new chunk is included automatically by `HybridRetriever`, so Root Cause, Duplicate Detection, Remediation, and the historical search endpoint can retrieve it.

## Required data

- Bug title and description
- Stack trace or error log information
- Affected component
- Root cause
- Resolution
- Confirmed fix details (including deployment/merge or regression-test evidence)
- Resolution status, source, submission ID, severity, priority, and timestamps

Severity and priority are copied from the original submission when present. No synthetic values are generated.

## API

- `POST /api/v1/knowledge-base/resolved-bugs/{submission_id}/resolve-and-propose` — record the resolution and submit it for review in one operation.
- `POST /api/v1/knowledge-base/resolved-bugs/{submission_id}/propose` — submit an already-resolved bug for review.
- `GET /api/v1/knowledge-base/resolved-bugs/candidates?approval_status=pending` — list the review queue.
- `POST /api/v1/knowledge-base/resolved-bugs/candidates/{candidate_id}/approve` — validate, embed, and index.
- `POST /api/v1/knowledge-base/resolved-bugs/candidates/{candidate_id}/reject` — reject with optional review notes.

Example proposal body:

```json
{
  "component": "checkout-service",
  "root_cause": "The checkout handler dereferenced a nullable customer profile.",
  "resolution": "The handler now validates the profile and returns a controlled response.",
  "confirmed_fix": "Merged and deployed the null guard with a regression test.",
  "source": "TraceIQ"
}
```

## Data safety and limitations

- Pending and rejected candidates are never indexed.
- The approval transaction creates the defect, chunk, embedding, and approval state together; failures roll back.
- Duplicate source/submission IDs and duplicate content hashes are rejected.
- Embeddings are stored with the active configured model identifier. If the environment cannot load SentenceTransformers, the project's explicit fallback is recorded under its separate `fallback-hash:` model name; it is not misrepresented as a semantic transformer embedding. Dense semantic retrieval remains disabled in fallback mode while BM25/hybrid lexical retrieval continues to work.
- The review endpoints currently rely on the application's existing deployment/network access controls; this project snapshot does not implement user authentication or role-based reviewer authorization. Do not expose the review API publicly without adding those controls.
