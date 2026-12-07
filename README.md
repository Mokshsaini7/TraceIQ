# TraceIQ

**Intelligent bug diagnosis platform: from bug report to evidence-backed investigation guidance.**

TraceIQ accepts bug reports, stack traces, logs, and diagnostic attachments, runs them through a five-agent analysis pipeline, and searches a knowledge base of historical defects to surface likely causes, duplicates, and remediation steps.

> **Status: development build.** Diagnosis results are hypotheses and investigation guidance, not guaranteed root causes or automatically tested fixes. The bundled seed corpus contains 10 curated sample defects. It validates the ingestion path, not large-scale retrieval accuracy.

---

## Table of Contents

- [Key Features](#key-features)
- [Architecture](#architecture)
- [Tech Stack](#tech-stack)
- [Getting Started](#getting-started)
- [Usage Flow](#usage-flow)
- [API Reference](#api-reference)
- [Testing and Evaluation](#testing-and-evaluation)
- [Project Milestones](#project-milestones)
- [Documentation](#documentation)
- [Known Limitations](#known-limitations)
- [License](#license)

---

## Key Features

- **Five-agent diagnosis pipeline:** Triage, Log Analysis, Root Cause, Duplicate Detection, and Remediation run in sequence, each building on the previous agents' output.
- **Automatic intake analysis:** every new submission immediately runs Triage and Log Analysis independently and stores a versioned combined context for downstream agents.
- **Multi-language stack trace forensics:** normalizes exception types, messages, failure locations, and ordered code paths from Python, JVM, JavaScript, .NET, Go, Rust, C/C++, Ruby, and PHP traces, plus common JSON structured logs.
- **Hybrid historical search:** BM25 keyword retrieval (via `rank-bm25`, with a built-in fallback) plus optional SentenceTransformer vector retrieval.
- **Structured findings:** ranked root-cause hypotheses, duplicate classification, evidence-grounded remediation, and a unified findings projection with statuses, evidence, and limitations.
- **Partial-report preservation:** if a later pipeline stage fails, earlier results are kept and shown rather than discarded.
- **Optional LLM refinement:** Anthropic-powered refinement when `ANTHROPIC_API_KEY` is configured.
- **Safe attachment handling:** uploaded files are analyzed as text only. Uploaded code is never executed.
- **Honest error handling:** API failures surface as errors. The UI never substitutes mock reports.

## Architecture

```
 Bug report + logs + attachments
              │
              ▼
   ┌─────────────────────────┐
   │   Intake Orchestrator   │   runs on every new submission
   │  Triage  +  Log Analysis│──► versioned analysis_context
   └─────────────────────────┘
              │  POST /diagnosis/trigger
              ▼
   ┌─────────────────────────┐
   │  Diagnosis Pipeline     │
   │  Root Cause             │
   │  Duplicate Detection    │◄── BM25 + vector search over
   │  Remediation            │    historical defect knowledge base
   └─────────────────────────┘
              │
              ▼
   Structured findings report (JSON + Markdown export)
```

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React 18, TypeScript, Vite |
| Backend | Python 3.11, FastAPI, SQLAlchemy, Pydantic |
| Database | SQLite (local development); PostgreSQL with pgvector supported |
| Retrieval | BM25 (`rank-bm25`), optional SentenceTransformers embeddings |
| LLM (optional) | Anthropic API |
| Testing | pytest, custom agent evaluation harness |

> The orchestrator is a sequential Python pipeline (not LangGraph), and vector storage uses PostgreSQL/pgvector (not Qdrant).

## Getting Started

### Prerequisites

- Python 3.11
- Node.js and npm
- (Optional) PostgreSQL with pgvector, an `ANTHROPIC_API_KEY`

### 1. Start the backend (Windows PowerShell)

```powershell
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev,ml]"
uvicorn bugdiag.main:app --reload --host 127.0.0.1 --port 8000
```

The optional `ml` extras install SentenceTransformers and PyTorch. The first model load may download model files. If the model is unavailable, the health endpoint reports degraded embedding mode and hybrid retrieval falls back to BM25.

### 2. Start the frontend

In a second terminal:

```powershell
cd frontend
npm ci
npm run dev
```

- App: <http://localhost:5173>
- API docs (Swagger): <http://127.0.0.1:8000/docs>

### Configuration

| Variable | Where | Purpose |
|---|---|---|
| `VITE_API_BASE_URL` | `frontend/.env` | Backend URL, if not `http://localhost:8000/api/v1` |
| `CORS_ORIGINS` | backend environment | Must include the frontend origin |
| `ANTHROPIC_API_KEY` | backend environment | Enables optional LLM refinement |

## Usage Flow

1. **Submit a bug.** The intake orchestrator automatically runs Triage and Log Analysis on the description, stack trace, and error logs.
2. **Review intake results.** Both agent outputs, per-agent status, evidence gaps, and errors are saved in the versioned `analysis_context`. A missing log does not block submission, and one agent failing does not suppress the other's result.
3. **Attach diagnostics** (optional). Files are safely extracted as text during full diagnosis.
4. **Run full diagnosis.** The pipeline reuses valid intake results and passes them to Root Cause, Duplicate Detection, and Remediation.
5. **Read the report.** The frontend shows the diagnosis report, and the backend retains execution telemetry.

## API Reference

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/v1/health` | Database and embedding health |
| `POST` / `GET` | `/api/v1/submissions` | Create or list submissions (POST runs intake Triage and Log Analysis) |
| `GET` | `/api/v1/submissions/{submission_id}/context` | Versioned combined Triage + Log Analysis context |
| `POST` | `/api/v1/submissions/{id}/attachments` | Upload diagnostic attachments |
| `POST` | `/api/v1/diagnosis/trigger` | Run or re-run the diagnosis pipeline |
| `GET` | `/api/v1/diagnosis/{id}` | Saved diagnosis report (backward-compatible) |
| `GET` | `/api/v1/diagnosis/{id}/findings` | Unified findings projection with statuses, evidence, and limitations |
| `GET` | `/api/v1/diagnosis/{id}/logs` | Agent execution logs |
| `POST` | `/api/v1/search/historical` | Search historical defects |
| `GET` | `/api/v1/knowledge-base/stats` | Knowledge-base record counts |

Full interactive documentation is available at `/docs` when the backend is running.

## Testing and Evaluation

### Backend tests

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
pytest -q
```

The Phase 4 continuation currently passes **90 backend tests**.

### Agent benchmark

```powershell
python backend/scripts/run_agent_benchmark.py
```

The benchmark covers all 10 seeded Mozilla, Apache, and Eclipse defects, eight labelled stack-trace and log-format fixtures, and description-only, log-only, missing, and messy input shapes. Results are written to:

- `reports/milestone2_agent_benchmark.json` (machine-readable)
- `reports/MILESTONE_2_AGENT_EVALUATION.md` (summary)

Gold labels live in `datasets/benchmarks/milestone2_gold_labels.json`. The results are a small-sample engineering regression check, **not** a production accuracy claim.

### Frontend build

```powershell
cd frontend
npm ci
npm run build
```

> The Phase 4 frontend build and browser verification are still outstanding.

### Smoke test and full verification

```powershell
py scripts/traceiq_smoke_test.py      # read-only; checks frontend, backend, health, OpenAPI, KB stats
.\scripts\verify_milestone1.ps1       # Python compile + full pytest suite + frontend build
```

## Project Milestones

| Milestone | Focus |
|---|---|
| **M1** | Core platform: submissions, attachments, five-agent pipeline, verification script |
| **M2.3** | First-level triage with severity and priority rubric |
| **M2.4** | Stack trace and log forensics across multiple languages |
| **M2.5** | Multi-agent intake orchestration with versioned `analysis_context` |
| **M2.6** | Final evaluation harness and regression improvements |
| **M3** | Advanced diagnosis: ranked hypotheses, duplicate classification, grounded remediation |
| **M3 Phase 4** | Unified findings endpoint, partial-report preservation, consolidated evidence attribution, expanded Markdown export |

## Documentation

**Current (Milestone 3)**

- [Milestone 3 status](docs/MILESTONE_3_STATUS.md)
- [Phase 4 structured findings](docs/MILESTONE_3_PHASE_4_STRUCTURED_FINDINGS.md)
- [Phase 4 test report](reports/MILESTONE_3_PHASE_4_TEST_REPORT.md)
- [Phase 4 Windows and Git guide](docs/MILESTONE_3_PHASE_4_WINDOWS_AND_GIT_GUIDE.md)

**Milestone 2**

- [Demo guide](DEMO_GUIDE.md)
- [Final evaluation release notes (2.6)](TraceIQ-Milestone-2.6-Final-Evaluation-Release-Notes.md)
- [Agent evaluation report](reports/MILESTONE_2_AGENT_EVALUATION.md)
- [Triage upgrade guide (2.3)](docs/MILESTONE_2_3_TRIAGE_UPGRADE.md)
- [Stack trace forensics agent (2.4)](docs/MILESTONE_2_4_STACK_TRACE_FORENSICS_AGENT.md)
- [Multi-agent orchestration (2.5)](TraceIQ-Milestone-2.5-Multi-Agent-Orchestration.md)

**Quality and reliability**

- [Backend reliability report](docs/TRACEIQ_BACKEND_RELIABILITY_REPORT.md)
- [Test report](TraceIQ-Test-Report.md)

## Known Limitations

- **Synchronous execution.** The orchestrator runs in the API process. There is no durable background worker or queue.
- **No authentication.** Login, user accounts, JWT issuance, and API authorization are not implemented. Do not expose this build publicly as a multi-user service.
- **Embedding fallback.** If the SentenceTransformers model cannot load, a deterministic hash-vector fallback is used. It is not semantic inference, though BM25 lexical retrieval still works.
- **Small knowledge base.** The seed corpus is 10 curated defects. Check `/api/v1/knowledge-base/stats` for the actual record count.
- **Hypotheses, not verdicts.** Outputs guide investigation and are not verified fixes.

## License

Released under the MIT License. See [LICENSE](LICENSE).
