"""SwingPilot AI backend entry point."""

import subprocess
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.logging import configure_logging, get_logger
from app.db.health import check_database

logger = get_logger(__name__)


def _run_migrations() -> None:
    """Run alembic upgrade head on startup so the schema is always current."""
    try:
        backend_dir = Path(__file__).resolve().parent.parent
        result = subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            cwd=backend_dir,
            capture_output=True,
            text=True,
            timeout=60,
        )
        if result.returncode == 0:
            logger.info("Alembic migrations applied: %s", result.stdout.strip() or "already up to date")
        else:
            logger.error("Alembic migration failed (rc=%d): %s", result.returncode, result.stderr.strip())
    except Exception as exc:  # noqa: BLE001
        logger.error("Could not run Alembic migrations: %s", exc)


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    logger.info("Starting %s v%s (%s)", settings.APP_NAME, settings.APP_VERSION, settings.APP_ENV)
    if settings.database_configured:
        _run_migrations()
    else:
        logger.info("Skipping Alembic migrations: DATABASE_URL is not configured")
    status = check_database()
    if status["status"] == "ok":
        logger.info("Database reachable (%s ms)", status["latency_ms"])
    else:
        # A missing database must not stop the API: the UI reports the real state.
        logger.warning("Database %s: %s", status["status"], status["detail"])
    yield
    logger.info("Shutting down %s", settings.APP_NAME)


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        description=settings.APP_TAGLINE,
        version=settings.APP_VERSION,
        docs_url="/docs",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(Exception)
    async def _unhandled(req: Request, exc: Exception):
        import traceback as _tb
        detail = _tb.format_exc()
        logger.error("Unhandled exception: %s", detail)
        return JSONResponse(status_code=500, content={"detail": str(exc), "traceback": detail})

    app.include_router(api_router, prefix=settings.API_V1_PREFIX)

    @app.get("/", include_in_schema=False)
    def root() -> dict:
        return {
            "name": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "docs": "/docs",
            "api": settings.API_V1_PREFIX,
        }

    return app


app = create_app()
