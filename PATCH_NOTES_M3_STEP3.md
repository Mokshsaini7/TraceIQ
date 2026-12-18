# TraceIQ Milestone 3 – Step 3 progress fix

## What changed
- The backend now writes a `running` execution-log record before Knowledge Retrieval, Root Cause, Duplicate Detection, and Remediation start. Existing completion records remain unchanged.
- The Diagnose Defect Studio modal polls `/api/v1/diagnosis/{submission_id}/logs` every 1.5 seconds while diagnosis is running and displays the latest backend statuses/timings/errors.
- The diagnosis HTTP timeout was raised from 120 seconds to 300 seconds to accommodate first-run model/index initialization and longer local runs.

## Why
Previously, the UI displayed one generic “Run downstream diagnosis agents” spinner and waited for the entire synchronous diagnosis request. It did not expose which backend stage was active. The new execution log records make that stage observable.

## Run after replacing the project
Backend (from `TraceIQ/backend`):
```powershell
.\.venv\Scripts\Activate.ps1
uvicorn bugdiag.main:app --reload --host 127.0.0.1 --port 8000
```
Frontend (from `TraceIQ/frontend`):
```powershell
npm install
npm run dev
```

## Verify
1. Submit a bug report.
2. During step 3, the modal should show entries such as `KnowledgeRetrieval: running`, `RootCauseAgent: running`, and their completion statuses.
3. If it remains on a `running` entry, inspect the backend terminal at the same time; that identifies the exact stage to investigate.
4. Agent execution logs are also available from `GET /api/v1/diagnosis/{submission_id}/logs`.

## Important
This update fixes the missing progress visibility and gives the request more time. It does not claim to cure every possible slow/hung third-party model, database, or retrieval operation. If one stage remains `running` indefinitely, its backend log output is needed to diagnose that stage specifically.
