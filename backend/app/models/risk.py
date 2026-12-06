"""Persistence for the Phase 7 risk engine.

Like every other table in the project, these are optional: the risk engines run
entirely in memory from whatever the service passes them, and persistence only
stores the risk profile and the recorded portfolio/loss/equity history so that
risk controls survive a backend restart rather than silently resetting.

The engines themselves (app.risk) never import these models - the dependency
runs one way, service -> models, so the risk arithmetic stays testable without
a database.
"""

from datetime import date, datetime
from typing import Optional

from sqlalchemy import (
    Date, DateTime, Float, ForeignKey, Index, Integer, String, Text,
    UniqueConstraint, func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class RiskProfileRecord(Base):
    """The user's active risk policy, stored as its full configuration.

    One row per named profile; a single row is marked active. The whole policy
    lives in ``config`` (JSON) so adding a policy field never needs a migration.
    """

    __tablename__ = "risk_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    preset: Mapped[str] = mapped_column(String(32), nullable=False, default="moderate")
    is_active: Mapped[bool] = mapped_column(nullable=False, default=False)
    config: Mapped[dict] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    __table_args__ = (
        UniqueConstraint("name", name="uq_risk_profiles_name"),
        Index("ix_risk_profiles_active", "is_active"),
    )


class PortfolioPosition(Base):
    """A position the user has recorded, for portfolio-risk evaluation."""

    __tablename__ = "portfolio_positions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    entry_price: Mapped[float] = mapped_column(Float, nullable=False)
    stop_loss: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    target1: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    target2: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    current_price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    sector: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    direction: Mapped[str] = mapped_column(String(8), nullable=False, default="long")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="open")
    opened_at: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    __table_args__ = (Index("ix_portfolio_positions_status", "status"),)


class ClosedTradeRecord(Base):
    """A realised trade, for daily/weekly loss-limit tracking (session-dated)."""

    __tablename__ = "closed_trades"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32), nullable=False)
    realized_pnl: Mapped[float] = mapped_column(Float, nullable=False)
    sector: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    #: Exchange-session date the trade is attributed to (loss limits bucket on this).
    closed_at: Mapped[date] = mapped_column(Date, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (Index("ix_closed_trades_closed_at", "closed_at"),)


class EquitySnapshot(Base):
    """One equity observation, for drawdown tracking across restarts."""

    __tablename__ = "equity_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    at: Mapped[date] = mapped_column(Date, nullable=False)
    equity: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        UniqueConstraint("at", name="uq_equity_snapshots_at"),
        Index("ix_equity_snapshots_at", "at"),
    )


class RiskAssessmentRecord(Base):
    """An append-only record of risk assessments, for audit and history."""

    __tablename__ = "risk_assessments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32), nullable=False)
    verdict: Mapped[str] = mapped_column(String(32), nullable=False)
    approved_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    planned_risk: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    limiting_constraint: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    detail: Mapped[dict] = mapped_column(JSONB, nullable=False)
    assessed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (Index("ix_risk_assessments_symbol", "symbol"),)
