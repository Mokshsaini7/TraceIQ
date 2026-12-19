"""BugDiag FastAPI Application Entrypoint.
Production-minded, asynchronous, modular backend for defect diagnosis.
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import os
import threading
import time
from pathlib import Path

from bugdiag.core.config import get_settings
from bugdiag.core.logging import setup_logging, get_logger
from bugdiag.database.session import init_db, SessionLocal
from bugdiag.embeddings.factory import start_embedding_warmup
from bugdiag.services.knowledge_service import KnowledgeService
from bugdiag.api.routes import (
    health_router,
    submissions_router,
    diagnosis_router,
    knowledge_router,
    search_router,
    system_router,
    stats_router,
    analytics_router,
    resolved_bug_knowledge_router
)

setup_logging()
logger = get_logger("main")
settings = get_settings()

def _start_keep_alive_pinger() -> None:
    """Ping our own public health URL every 5 minutes so Render's free plan never idles out.

    Active only on Render (it sets RENDER_EXTERNAL_URL) or when KEEP_ALIVE_URL is set, so it
    does nothing on a developer machine. Set KEEP_ALIVE=false to turn it off.
    """
    base = os.getenv("KEEP_ALIVE_URL") or os.getenv("RENDER_EXTERNAL_URL")
    if not base or os.getenv("KEEP_ALIVE", "true").lower() in {"0", "false", "no", "off"}:
        return
    target = base.rstrip("/") + f"{settings.API_V1_PREFIX}/health"
    interval = max(30, int(os.getenv("KEEP_ALIVE_INTERVAL_SECONDS", "300")))

    def _loop() -> None:
        import httpx
        while True:
            time.sleep(interval)
            try:
                status = httpx.get(target, timeout=20).status_code
                logger.info("Keep-alive ping %s -> %s", target, status)
            except Exception as exc:  # never let the pinger crash the app
                logger.warning("Keep-alive ping failed: %s", exc)

    threading.Thread(target=_loop, name="keep-alive", daemon=True).start()
    logger.info("Keep-alive pinger started: %s every %ss", target, interval)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Initialize DB tables & seed initial sample knowledge base if empty
    start_embedding_warmup()  # load the ML model in the background; never block requests
    _start_keep_alive_pinger()
    logger.info("Initializing BugDiag database schema...")
    try:
        init_db()
        import threading

        def _seed_knowledge_base():
            db = SessionLocal()
            try:
                k_service = KnowledgeService(db)
                stats = k_service.get_stats()
                if stats["total_defects"] == 0:
                    logger.info("Knowledge base is empty. Auto-ingesting authentic benchmark datasets...")
                    raw_dir = Path(settings.DATASETS_DIR) if settings.DATASETS_DIR else Path(__file__).resolve().parent.parent.parent / "datasets" / "raw"
                    defaults = [
                        ("Mozilla Defect Repository Sample", "Mozilla", raw_dir / "mozilla_defects_sample.json", "json"),
                        ("Apache Project Defect Benchmark", "Apache", raw_dir / "apache_defects_sample.csv", "csv"),
                        ("Eclipse Platform Defect Archive", "Eclipse", raw_dir / "eclipse_defects_sample.json", "json")
                    ]
                    for name, src, path, fmt in defaults:
                        if path.is_file():
                            logger.info(f"Auto-ingesting {name} from {path}...")
                            k_service.import_local_path(name=name, source=src, file_path=str(path), format_type=fmt)
                    logger.info("Auto-ingestion of default benchmark datasets completed successfully.")
            except Exception:
                logger.exception("Background knowledge-base seeding failed.")
            finally:
                db.close()

        threading.Thread(target=_seed_knowledge_base, name="kb-seed", daemon=True).start()
    except Exception as e:
        logger.exception("Application startup initialization failed.")
        # In production, starting without a working persistent database can make
        # writes fail or hide an operational outage behind a healthy web process.
        if settings.APP_ENV.lower() in {"production", "prod"}:
            raise

    yield

    # Shutdown
    logger.info("Shutting down BugDiag backend...")

app = FastAPI(
    title=settings.APP_NAME,
    description="TraceIQ — Intelligent Bug Diagnosis and Fix Recommendation Platform",
    version="0.2.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json"
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    # Vite moves to 5174/5175... when 5173 is busy; accept any local dev port so the
    # browser never blocks API calls with a CORS error ("Network Error" in the UI).
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include Routers under API V1 prefix
api_prefix = settings.API_V1_PREFIX
app.include_router(health_router, prefix=api_prefix)
app.include_router(submissions_router, prefix=api_prefix)
app.include_router(diagnosis_router, prefix=api_prefix)
app.include_router(knowledge_router, prefix=api_prefix)
app.include_router(search_router, prefix=api_prefix)
app.include_router(system_router, prefix=api_prefix)
app.include_router(stats_router, prefix=api_prefix)
app.include_router(analytics_router, prefix=api_prefix)
app.include_router(resolved_bug_knowledge_router, prefix=api_prefix)

@app.get("/")
def root():
    return {
        "message": "Welcome to TraceIQ API — Intelligent Bug Diagnosis Platform",
        "milestone": "Milestone 1 — Foundation & Bug Understanding",
        "docs": "/docs",
        "health": f"{settings.API_V1_PREFIX}/health"
    }
