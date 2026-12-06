"""Database connectivity verification.

This never raises: callers get a structured status so the UI can show the real
state of the connection instead of a fabricated "connected" badge.
"""

import time
from typing import Any, Dict

from sqlalchemy import text

from app.core.config import settings
from app.core.logging import get_logger
from app.db.session import DatabaseNotConfigured, get_engine

logger = get_logger(__name__)

STATUS_OK = "ok"
STATUS_NOT_CONFIGURED = "not_configured"
STATUS_UNAVAILABLE = "unavailable"


def check_database() -> Dict[str, Any]:
    """Run a real round trip against PostgreSQL and report what happened."""
    if not settings.database_configured:
        return {
            "status": STATUS_NOT_CONFIGURED,
            "url": None,
            "latency_ms": None,
            "server_version": None,
            "migrations_applied": None,
            "detail": (
                "DATABASE_URL is not set. The database layer is implemented but "
                "has nothing to connect to yet."
            ),
        }

    started = time.perf_counter()
    try:
        engine = get_engine()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            version = conn.execute(text("SHOW server_version")).scalar_one()
            try:
                revision = conn.execute(
                    text("SELECT version_num FROM alembic_version")
                ).scalar_one_or_none()
            except Exception:
                # Table absent simply means migrations have not been run yet.
                revision = None
        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        return {
            "status": STATUS_OK,
            "url": settings.database_url_safe,
            "latency_ms": latency_ms,
            "server_version": str(version),
            "migrations_applied": revision,
            "detail": "Connection verified with a live query.",
        }
    except DatabaseNotConfigured as exc:
        return {
            "status": STATUS_NOT_CONFIGURED,
            "url": None,
            "latency_ms": None,
            "server_version": None,
            "migrations_applied": None,
            "detail": str(exc),
        }
    except Exception as exc:  # noqa: BLE001 - surfaced to the client verbatim
        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        logger.warning("Database health check failed: %s", exc)
        return {
            "status": STATUS_UNAVAILABLE,
            "url": settings.database_url_safe,
            "latency_ms": latency_ms,
            "server_version": None,
            "migrations_applied": None,
            "detail": f"{type(exc).__name__}: {exc}",
        }
