"""Persistence for the Phase 8 portfolio & trade management engine.

The authoritative lifecycle store. Money and prices use Numeric (fixed decimal),
never Float, because cash accounting must balance exactly — this is the one place
in the project that handles real capital. The ledger is append-only and the
single source of truth for cash; a unique (portfolio_id, idempotency_key) index
makes a duplicated deposit or exit impossible to record twice.

The pure engine (app.portfolio) never imports these models; the dependency runs
one way, service -> models, so the accounting stays testable without a database.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import (
    Boolean, Date, DateTime, ForeignKey, Index, Integer, Numeric, String, Text,
    UniqueConstraint, func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

MONEY = Numeric(18, 4)
PX = Numeric(18, 4)


class Portfolio(Base):
    __tablename__ = "portfolios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False, default="My Portfolio")
    base_currency: Mapped[str] = mapped_column(String(8), nullable=False, default="INR")
    initial_capital: Mapped[Decimal] = mapped_column(MONEY, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    positions: Mapped[List["TradePositionRecord"]] = relationship(back_populates="portfolio", cascade="all, delete-orphan")
    ledger: Mapped[List["PortfolioLedgerEntry"]] = relationship(back_populates="portfolio", cascade="all, delete-orphan")

    __table_args__ = (
        UniqueConstraint("name", name="uq_portfolios_name"),
        Index("ix_portfolios_active", "is_active"),
    )


class PortfolioLedgerEntry(Base):
    __tablename__ = "portfolio_ledger"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("portfolios.id"), nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    position_id: Mapped[Optional[int]] = mapped_column(ForeignKey("trade_positions.id"), nullable=True)
    symbol: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    reason: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")
    meta: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    portfolio: Mapped["Portfolio"] = relationship(back_populates="ledger")

    __table_args__ = (
        UniqueConstraint("portfolio_id", "idempotency_key", name="uq_portfolio_ledger_idem"),
        Index("ix_portfolio_ledger_portfolio_id", "portfolio_id"),
        Index("ix_portfolio_ledger_position_id", "position_id"),
        Index("ix_portfolio_ledger_at", "at"),
    )


class TradePositionRecord(Base):
    __tablename__ = "trade_positions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("portfolios.id"), nullable=False)
    symbol: Mapped[str] = mapped_column(String(32), nullable=False)
    exchange: Mapped[str] = mapped_column(String(16), nullable=False, default="NSE")
    name: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    sector: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    direction: Mapped[str] = mapped_column(String(8), nullable=False, default="long")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="OPEN")

    original_stop: Mapped[Optional[Decimal]] = mapped_column(PX, nullable=True)
    stop_loss: Mapped[Optional[Decimal]] = mapped_column(PX, nullable=True)
    original_target1: Mapped[Optional[Decimal]] = mapped_column(PX, nullable=True)
    original_target2: Mapped[Optional[Decimal]] = mapped_column(PX, nullable=True)
    target1: Mapped[Optional[Decimal]] = mapped_column(PX, nullable=True)
    target2: Mapped[Optional[Decimal]] = mapped_column(PX, nullable=True)

    source: Mapped[str] = mapped_column(String(16), nullable=False, default="manual")
    plan_ref: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    thesis: Mapped[str] = mapped_column(Text, nullable=False, default="")
    entry_rationale: Mapped[str] = mapped_column(Text, nullable=False, default="")
    setup_type: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")

    opened_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_updated: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    portfolio: Mapped["Portfolio"] = relationship(back_populates="positions")
    entries: Mapped[List["TradeEntryRecord"]] = relationship(back_populates="position", cascade="all, delete-orphan")
    exits: Mapped[List["TradeExitRecord"]] = relationship(back_populates="position", cascade="all, delete-orphan")
    events: Mapped[List["TradeEventRecord"]] = relationship(back_populates="position", cascade="all, delete-orphan")
    stop_history: Mapped[List["StopHistoryRecord"]] = relationship(back_populates="position", cascade="all, delete-orphan")
    target_history: Mapped[List["TargetHistoryRecord"]] = relationship(back_populates="position", cascade="all, delete-orphan")
    journal: Mapped[Optional["TradeJournalRecord"]] = relationship(back_populates="position", uselist=False, cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_trade_positions_portfolio_id", "portfolio_id"),
        Index("ix_trade_positions_status", "status"),
        Index("ix_trade_positions_symbol", "symbol"),
    )


class TradeEntryRecord(Base):
    __tablename__ = "trade_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    position_id: Mapped[int] = mapped_column(ForeignKey("trade_positions.id"), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    price: Mapped[Decimal] = mapped_column(PX, nullable=False)
    charges: Mapped[Decimal] = mapped_column(MONEY, nullable=False, default=0)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")

    position: Mapped["TradePositionRecord"] = relationship(back_populates="entries")

    __table_args__ = (
        UniqueConstraint("position_id", "idempotency_key", name="uq_trade_entries_idem"),
        Index("ix_trade_entries_position_id", "position_id"),
    )


class TradeExitRecord(Base):
    __tablename__ = "trade_exits"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    position_id: Mapped[int] = mapped_column(ForeignKey("trade_positions.id"), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    price: Mapped[Decimal] = mapped_column(PX, nullable=False)
    charges: Mapped[Decimal] = mapped_column(MONEY, nullable=False, default=0)
    reason: Mapped[str] = mapped_column(String(32), nullable=False, default="manual")
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    note: Mapped[str] = mapped_column(Text, nullable=False, default="")

    position: Mapped["TradePositionRecord"] = relationship(back_populates="exits")

    __table_args__ = (
        UniqueConstraint("position_id", "idempotency_key", name="uq_trade_exits_idem"),
        Index("ix_trade_exits_position_id", "position_id"),
    )


class TradeEventRecord(Base):
    __tablename__ = "trade_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    position_id: Mapped[int] = mapped_column(ForeignKey("trade_positions.id"), nullable=False)
    previous: Mapped[str] = mapped_column(String(24), nullable=False)
    new: Mapped[str] = mapped_column(String(24), nullable=False)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reason: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    related_transaction: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    price: Mapped[Optional[Decimal]] = mapped_column(PX, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    position: Mapped["TradePositionRecord"] = relationship(back_populates="events")

    __table_args__ = (Index("ix_trade_events_position_id", "position_id"),)


class StopHistoryRecord(Base):
    __tablename__ = "stop_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    position_id: Mapped[int] = mapped_column(ForeignKey("trade_positions.id"), nullable=False)
    previous_level: Mapped[Optional[Decimal]] = mapped_column(PX, nullable=True)
    new_level: Mapped[Decimal] = mapped_column(PX, nullable=False)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reason: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="user")

    position: Mapped["TradePositionRecord"] = relationship(back_populates="stop_history")

    __table_args__ = (Index("ix_stop_history_position_id", "position_id"),)


class TargetHistoryRecord(Base):
    __tablename__ = "target_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    position_id: Mapped[int] = mapped_column(ForeignKey("trade_positions.id"), nullable=False)
    label: Mapped[str] = mapped_column(String(16), nullable=False, default="target1")
    previous_level: Mapped[Optional[Decimal]] = mapped_column(PX, nullable=True)
    new_level: Mapped[Optional[Decimal]] = mapped_column(PX, nullable=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reason: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="user")

    position: Mapped["TradePositionRecord"] = relationship(back_populates="target_history")

    __table_args__ = (Index("ix_target_history_position_id", "position_id"),)


class TradeJournalRecord(Base):
    __tablename__ = "trade_journal"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    position_id: Mapped[int] = mapped_column(ForeignKey("trade_positions.id"), nullable=False)
    thesis: Mapped[str] = mapped_column(Text, nullable=False, default="")
    entry_reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    exit_rationale: Mapped[str] = mapped_column(Text, nullable=False, default="")
    strategy: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    setup_type: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    market_conditions: Mapped[str] = mapped_column(Text, nullable=False, default="")
    mistakes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    lessons: Mapped[str] = mapped_column(Text, nullable=False, default="")
    emotional_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    tags: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    position: Mapped["TradePositionRecord"] = relationship(back_populates="journal")

    __table_args__ = (
        UniqueConstraint("position_id", name="uq_trade_journal_position_id"),
        Index("ix_trade_journal_position_id", "position_id"),
    )


class PortfolioSnapshotRecord(Base):
    __tablename__ = "portfolio_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("portfolios.id"), nullable=False)
    at: Mapped[date] = mapped_column(Date, nullable=False)
    equity: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    cash: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    invested: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    realized_pnl: Mapped[Decimal] = mapped_column(MONEY, nullable=False, default=0)
    unrealized_pnl: Mapped[Optional[Decimal]] = mapped_column(MONEY, nullable=True)
    meta: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        UniqueConstraint("portfolio_id", "at", name="uq_portfolio_snapshots_at"),
        Index("ix_portfolio_snapshots_portfolio_id", "portfolio_id"),
    )
