# Phase 4 — Windows CMD and Git Guide

## Backend (Command Prompt)

```cmd
cd /d C:\Projects\TraceIQ\backend
py -3.11 -m venv .venv
.venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -e ".[dev,ml]"
python -m pytest -q
python -m compileall -q bugdiag tests
uvicorn bugdiag.main:app --reload --host 127.0.0.1 --port 8000
```

If the optional ML dependencies are not required for a local demo, install `.[dev]` instead of `.[dev,ml]`. API docs: `http://127.0.0.1:8000/docs`.

## Frontend (second Command Prompt)

```cmd
cd /d C:\Projects\TraceIQ\frontend
npm ci
npm run build
npm run dev
```

Open `http://localhost:5173`. The backend must be running. Configure `VITE_API_BASE_URL` in `frontend/.env` if the API is not at `http://localhost:8000/api/v1`.

## Update the existing GitHub repository without losing history

The delivered ZIP contains the complete `TraceIQ/` source folder but intentionally excludes `.git`. The supplied ZIP also had no `.git` metadata, so its branch and local commit history could not be inspected. Do not run `git init` in the extracted deliverable, delete the remote repository, or force-push.

1. Open CMD in the parent directory of your existing local clone.
2. Review and preserve any local work before replacing files:

```cmd
cd /d C:\Projects\TraceIQ
git status --short --branch
git remote -v
git fetch origin
git branch --show-current
git log --oneline --decorate -5
```

3. If there are uncommitted changes, commit or separately back them up before extraction. Pull the current branch using fast-forward only (replace `<branch>` with the branch printed above):

```cmd
git pull --ff-only origin <branch>
```

4. Extract `TraceIQ-Milestone-3-Phase-4-Updated.zip` into the **parent folder** of the clone (for example `C:\Projects`) so the archive's `TraceIQ\` files overlay the existing working tree. Use 7-Zip if installed:

```cmd
7z x "C:\Downloads\TraceIQ-Milestone-3-Phase-4-Updated.zip" -o"C:\Projects" -aoa
```

The archive has no `.git` directory, so the existing clone's Git history and remote configuration remain in place.

5. Review changes before staging or committing:

```cmd
cd /d C:\Projects\TraceIQ
git status --short
git diff --check
git diff --stat
git diff
```

6. Stage, commit, and push only after reviewing the diff:

```cmd
git add -A
git status --short
git commit -m "Implement Milestone 3 Phase 4 unified findings"
git push origin <branch>
```

Never use `git push --force` for this update. If the remote branch advanced, fetch and reconcile the changes rather than overwriting remote work.
