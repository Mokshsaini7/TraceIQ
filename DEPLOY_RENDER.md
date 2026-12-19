# Deploying TraceIQ on Render

## 1. Push the project to GitHub
Push this folder to your repo (the `render.yaml` and `.github/workflows/keep-alive.yml` must be in it).

## 2. Create both services from the blueprint
1. Render dashboard -> **New -> Blueprint** -> connect the repo -> **Apply**.
2. When asked for the two values marked "sync: false", just put a placeholder (e.g. `https://placeholder`) for now.
3. Wait for `traceiq-backend` to turn **Live** and open `https://<backend>.onrender.com/docs`.

## 3. Wire the two together
1. Copy the frontend URL (`https://traceiq-frontend.onrender.com`).
2. Backend service -> **Environment** -> `CORS_ORIGINS` = that frontend URL (https, no trailing slash) -> Save.
3. Frontend service -> **Environment** -> `VITE_API_BASE_URL` = `https://<backend>.onrender.com/api/v1` -> Save, then **Manual Deploy -> Clear build cache & deploy** (Vite bakes it in at build time).

## 4. Keep the backend awake (every 5 minutes)
Two callers are included; use both:
* **Built-in self-ping** - the backend calls its own `/api/v1/health` every 5 minutes on Render (automatic; set `KEEP_ALIVE=false` to disable).
* **GitHub Actions ping** - wakes it up even if it ever stopped. Repo -> Settings -> Secrets and variables -> Actions -> **Variables** -> New variable `BACKEND_URL` = `https://<backend>.onrender.com`. Then Actions tab -> "Keep Render backend awake" -> Run workflow once to test.
* No-code alternative: add `https://<backend>.onrender.com/api/v1/health` as a 5-minute monitor on uptimerobot.com or cron-job.org.

## Notes
* Free plan: 750 instance-hours per month, enough for one always-on service.
* SQLite on the free plan is wiped on each redeploy/restart (sample knowledge base reloads itself; your submitted bugs do not persist). For persistence create a Render PostgreSQL database and set `DATABASE_URL` to its Internal Database URL (free databases expire after 30 days).
* The backend runs without the heavy ML packages (BM25 search). Do not add `.[ml]` on the free 512 MB plan.
