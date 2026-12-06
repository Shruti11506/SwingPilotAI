"""ORM models for Phase 9 — Strategy Lab & Backtesting Engine.

These tables are completely separate from the live portfolio tables.
Backtest trades NEVER appear in trade_positions; backtest equity
NEVER touches portfolio_ledger. The separation is enforced at the
model, service, and API layers.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    Boolean, Date, DateTime, ForeignKey, Index, Integer,
    Numeric, String, Text, UniqueConstraint, func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

MONEY = Numeric(18, 4)
PCT = Numeric(10, 6)


class Strategy(Base):
    __tablename__ = "strategies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    template_key: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    direction: Mapped[str] = mapped_column(String(8), nullable=False, default="long")
    entry_logic: Mapped[str] = mapped_column(String(8), nullable=False, default="AND")
    exit_logic: Mapped[str] = mapped_column(String(8), nullable=False, default="AND")
    tags: Mapped[List[Any]] = mapped_column(JSONB, nullable=False, default=list)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    rules: Mapped[List["StrategyRule"]] = relationship(back_populates="strategy", cascade="all, delete-orphan", order_by="StrategyRule.seq")
    backtest_runs: Mapped[List["BacktestRun"]] = relationship(back_populates="strategy")

    __table_args__ = (
        UniqueConstraint("name", name="uq_strategies_name"),
        Index("ix_strategies_is_active", "is_active"),
        Index("ix_strategies_template_key", "template_key"),
    )


class StrategyRule(Base):
    __tablename__ = "strategy_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    strategy_id: Mapped[int] = mapped_column(ForeignKey("strategies.id", ondelete="CASCADE"), nullable=False)
    rule_type: Mapped[str] = mapped_column(String(16), nullable=False)      # entry|exit|filter
    seq: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    left_indicator: Mapped[str] = mapped_column(String(64), nullable=False)
    left_params: Mapped[Dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    operator: Mapped[str] = mapped_column(String(16), nullable=False)
    right_type: Mapped[str] = mapped_column(String(16), nullable=False, default="value")
    right_value: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 6), nullable=True)
    right_indicator: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    right_params: Mapped[Dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    label: Mapped[str] = mapped_column(String(128), nullable=False, default="")

    strategy: Mapped["Strategy"] = relationship(back_populates="rules")

    __table_args__ = (Index("ix_strategy_rules_strategy_id", "strategy_id"),)


class BacktestRun(Base):
    __tablename__ = "backtest_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    strategy_id: Mapped[Optional[int]] = mapped_column(ForeignKey("strategies.id", ondelete="SET NULL"), nullable=True)
    strategy_snapshot: Mapped[Dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    symbols: Mapped[List[str]] = mapped_column(JSONB, nullable=False, default=list)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    initial_capital: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    commission_pct: Mapped[Decimal] = mapped_column(PCT, nullable=False, default=Decimal("0.001"))
    slippage_pct: Mapped[Decimal] = mapped_column(PCT, nullable=False, default=Decimal("0.001"))
    benchmark_symbol: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    position_sizing: Mapped[str] = mapped_column(String(32), nullable=False, default="fixed_pct")
    position_size_pct: Mapped[Optional[Decimal]] = mapped_column(PCT, nullable=True)
    max_open_positions: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    metrics: Mapped[Dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    risk_metrics: Mapped[Dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    benchmark_metrics: Mapped[Dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    total_trades: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    experiment_id: Mapped[Optional[int]] = mapped_column(ForeignKey("strategy_experiments.id", ondelete="SET NULL"), nullable=True)

    strategy: Mapped[Optional["Strategy"]] = relationship(back_populates="backtest_runs")
    trades: Mapped[List["BacktestTrade"]] = relationship(back_populates="run", cascade="all, delete-orphan")
    equity_curve: Mapped[List["BacktestEquityCurve"]] = relationship(back_populates="run", cascade="all, delete-orphan", order_by="BacktestEquityCurve.date")
    experiment: Mapped[Optional["StrategyExperiment"]] = relationship(back_populates="runs")

    __table_args__ = (
        Index("ix_backtest_runs_strategy_id", "strategy_id"),
        Index("ix_backtest_runs_status", "status"),
        Index("ix_backtest_runs_created_at", "created_at"),
        Index("ix_backtest_runs_experiment_id", "experiment_id"),
    )


class BacktestTrade(Base):
    __tablename__ = "backtest_trades"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("backtest_runs.id", ondelete="CASCADE"), nullable=False)
    symbol: Mapped[str] = mapped_column(String(32), nullable=False)
    direction: Mapped[str] = mapped_column(String(8), nullable=False, default="long")
    entry_date: Mapped[date] = mapped_column(Date, nullable=False)
    entry_price: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    exit_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    exit_price: Mapped[Optional[Decimal]] = mapped_column(MONEY, nullable=True)
    exit_reason: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    gross_pnl: Mapped[Optional[Decimal]] = mapped_column(MONEY, nullable=True)
    commission: Mapped[Decimal] = mapped_column(MONEY, nullable=False, default=Decimal("0"))
    slippage: Mapped[Decimal] = mapped_column(MONEY, nullable=False, default=Decimal("0"))
    net_pnl: Mapped[Optional[Decimal]] = mapped_column(MONEY, nullable=True)
    return_pct: Mapped[Optional[Decimal]] = mapped_column(PCT, nullable=True)
    hold_days: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    mae: Mapped[Optional[Decimal]] = mapped_column(PCT, nullable=True)
    mfe: Mapped[Optional[Decimal]] = mapped_column(PCT, nullable=True)
    entry_rule_matched: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    exit_rule_matched: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    run: Mapped["BacktestRun"] = relationship(back_populates="trades")

    __table_args__ = (
        Index("ix_backtest_trades_run_id", "run_id"),
        Index("ix_backtest_trades_symbol", "symbol"),
        Index("ix_backtest_trades_entry_date", "entry_date"),
    )


class BacktestEquityCurve(Base):
    __tablename__ = "backtest_equity_curve"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("backtest_runs.id", ondelete="CASCADE"), nullable=False)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    equity: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    cash: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    invested: Mapped[Decimal] = mapped_column(MONEY, nullable=False, default=Decimal("0"))
    open_positions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    benchmark_equity: Mapped[Optional[Decimal]] = mapped_column(MONEY, nullable=True)

    run: Mapped["BacktestRun"] = relationship(back_populates="equity_curve")

    __table_args__ = (
        Index("ix_backtest_equity_run_id", "run_id"),
        UniqueConstraint("run_id", "date", name="uq_backtest_equity_run_date"),
    )


class StrategyExperiment(Base):
    __tablename__ = "strategy_experiments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    tags: Mapped[List[Any]] = mapped_column(JSONB, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    runs: Mapped[List["BacktestRun"]] = relationship(back_populates="experiment")

    __table_args__ = (UniqueConstraint("name", name="uq_strategy_experiments_name"),)
