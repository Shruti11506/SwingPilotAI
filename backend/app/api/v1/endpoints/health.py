"""Health endpoints.

/health          - is the API process alive (never touches the database)
/health/database - real connectivity check against PostgreSQL
/health/system   - both, with an aggregate status
"""

from fastapi import APIRouter

from app.core.config import settings
from app.core.runtime import uptime_seconds
from app.db.health import STATUS_OK, check_database
from app.schemas.health import DatabaseHealth, ServiceHealth, SystemHealth

router = APIRouter(tags=["health"])


def _service_health() -> ServiceHealth:
    return ServiceHealth(
        app=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.APP_ENV,
        uptime_seconds=uptime_seconds(),
    )


@router.get("/health", response_model=ServiceHealth, summary="Liveness check")
def health() -> ServiceHealth:
    return _service_health()


@router.get(
    "/health/database",
    response_model=DatabaseHealth,
    summary="Verify database connectivity",
)
def database_health() -> DatabaseHealth:
    return DatabaseHealth(**check_database())


@router.get(
    "/health/system",
    response_model=SystemHealth,
    summary="Aggregate service and database health",
)
def system_health() -> SystemHealth:
    db = check_database()
    return SystemHealth(
        status="ok" if db["status"] == STATUS_OK else "degraded",
        service=_service_health(),
        database=DatabaseHealth(**db),
    )
