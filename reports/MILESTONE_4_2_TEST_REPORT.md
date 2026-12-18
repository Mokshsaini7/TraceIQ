# Milestone 4.2 — Test Report

**Scope:** Review-gated promotion of confirmed resolved platform submissions into the existing historical defect knowledge base.

## Verification performed

- `pytest -q`: **97 passed**.
- `python -m compileall -q bugdiag tests`: passed.
- FastAPI OpenAPI inspection: resolved-bug resolve-and-propose, proposal, candidate listing, approve, and reject routes are registered.
- Dedicated regression tests cover:
  - Requiring a resolved/fixed/closed status before proposing an already-resolved submission.
  - Resolve-and-propose flow.
  - Pending candidates not being indexed.
  - Human approval creating the historical defect, chunk, and embedding.
  - Retrieval of approved records through the existing BM25/hybrid corpus.
  - Duplicate candidate prevention.
  - Rejected candidates remaining out of the knowledge base.

## Environment and scope notes

- Tests use a deterministic fake 384-dimensional embedding provider to verify embedding persistence and retrieval integration without requiring a network model download.
- Production embedding generation uses the same configured `get_embedding_model()` factory as the existing RAG pipeline.
- The real SentenceTransformer model and live pgvector deployment were not exercised in this environment.
- Dense semantic retrieval remains unavailable when the configured embedding provider is operating in the project's explicit offline hash fallback mode; the fallback is stored under a separate model identifier. BM25/hybrid lexical retrieval remains available.
- No frontend review interface was added; the review workflow is exposed through documented REST endpoints.
- Existing application authentication/role-based reviewer authorization is not implemented in this repository snapshot. Protect review endpoints behind trusted network controls before public deployment.
