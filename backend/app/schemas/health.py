"""Response models for the health and metadata endpoints."""

from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class ServiceHealth(BaseModel):
    status: Literal["ok"] = "ok"
    app: str
    version: str
    environment: str
    uptime_seconds: float = Field(..., description="Seconds since process start")


class DatabaseHealth(BaseModel):
    status: Literal["ok", "not_configured", "unavailable"]
    url: Optional[str] = Field(None, description="Connection string with the password masked")
    latency_ms: Optional[float] = None
    server_version: Optional[str] = None
    migrations_applied: Optional[str] = Field(
        None, description="Current Alembic revision, or null if migrations have not run"
    )
    detail: str


class SystemHealth(BaseModel):
    status: Literal["ok", "degraded"]
    service: ServiceHealth
    database: DatabaseHealth


class PhaseInfo(BaseModel):
    number: int
    key: str
    title: str
    status: Literal["implemented", "planned"]
    capabilities: List[str]


class AppMeta(BaseModel):
    name: str
    tagline: str
    version: str
    environment: str
    api_prefix: str
    market: str = "Indian equities (NSE, with BSE support where practical)"
    default_holding_period_days: int
    default_risk_per_trade_pct: float
    phases: List[PhaseInfo]
