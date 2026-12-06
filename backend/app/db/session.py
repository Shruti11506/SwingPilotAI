"""Database engine and session management.

The engine is created lazily so the API can boot (and report its own health)
even when DATABASE_URL is absent or the server is unreachable.

Async support is optional — it is only imported when first used, so the
backend starts cleanly even without the ``greenlet`` package installed.
"""

from typing import Iterator, Optional

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_engine: Optional[Engine] = None
_session_factory: Optional[sessionmaker] = None


class DatabaseNotConfigured(RuntimeError):
    """Raised when database access is attempted without DATABASE_URL set."""


def get_engine() -> Engine:
    global _engine
    if not settings.database_configured:
        raise DatabaseNotConfigured(
            "DATABASE_URL is not set. Copy backend/.env.example to backend/.env "
            "and point DATABASE_URL at a PostgreSQL instance."
        )
    if _engine is None:
        logger.info("Creating database engine for %s", settings.database_url_safe)
        _engine = create_engine(
            settings.DATABASE_URL,
            echo=settings.DB_ECHO,
            pool_pre_ping=True,
            future=True,
            connect_args={"connect_timeout": settings.DB_CONNECT_TIMEOUT},
        )
    return _engine


def get_session_factory() -> sessionmaker:
    global _session_factory
    if _session_factory is None:
        _session_factory = sessionmaker(
            bind=get_engine(), autoflush=False, autocommit=False, future=True
        )
    return _session_factory


def get_db() -> Iterator[Session]:
    """FastAPI dependency yielding a synchronous database session."""
    session = get_session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def reset_engine() -> None:
    """Drop cached engine/session factory (used by tests)."""
    global _engine, _session_factory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _session_factory = None
