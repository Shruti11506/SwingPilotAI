"""Backtest orchestration service — Phase 9.

Bridges the API layer to the backtesting engine and DB persistence.
Runs the engine synchronously (FastAPI runs sync route handlers in a thread pool).
Writes results to the Phase 9 tables only — never to portfolio tables.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.backtest.engine import BacktestConfig, BacktestResult, run_backtest
from app.models.strategy_lab import (
    BacktestEquityCurve,
    BacktestRun,
    BacktestTrade,
    Strategy,
    StrategyExperiment,
    StrategyRule,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _run_to_dict(run: BacktestRun, include_trades: bool = False, include_curve: bool = False) -> Dict[str, Any]:
    d = {
        "id": run.id,
        "strategy_id": run.strategy_id,
        "symbols": run.symbols,
        "start_date": run.start_date.isoformat() if run.start_date else None,
        "end_date": run.end_date.isoformat() if run.end_date else None,
        "initial_capital": float(run.initial_capital),
        "commission_pct": float(run.commission_pct),
        "slippage_pct": float(run.slippage_pct),
        "benchmark_symbol": run.benchmark_symbol,
        "position_sizing": run.position_sizing,
        "position_size_pct": float(run.position_size_pct) if run.position_size_pct else None,
        "max_open_positions": run.max_open_positions,
        "status": run.status,
        "error_message": run.error_message,
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        "metrics": run.metrics,
        "risk_metrics": run.risk_metrics,
        "benchmark_metrics": run.benchmark_metrics,
        "total_trades": run.total_trades,
        "created_at": run.created_at.isoformat(),
        "experiment_id": run.experiment_id,
    }
    if include_trades and run.trades:
        d["trades"] = [_trade_to_dict(t) for t in run.trades]
    if include_curve and run.equity_curve:
        d["equity_curve"] = [_curve_to_dict(p) for p in run.equity_curve]
    return d


def _trade_to_dict(t: BacktestTrade) -> Dict[str, Any]:
    return {
        "id": t.id,
        "run_id": t.run_id,
        "symbol": t.symbol,
        "direction": t.direction,
        "entry_date": t.entry_date.isoformat() if t.entry_date else None,
        "entry_price": float(t.entry_price),
        "exit_date": t.exit_date.isoformat() if t.exit_date else None,
        "exit_price": float(t.exit_price) if t.exit_price else None,
        "exit_reason": t.exit_reason,
        "quantity": t.quantity,
        "gross_pnl": float(t.gross_pnl) if t.gross_pnl else None,
        "commission": float(t.commission),
        "slippage": float(t.slippage),
        "net_pnl": float(t.net_pnl) if t.net_pnl else None,
        "return_pct": float(t.return_pct) if t.return_pct is not None else None,
        "hold_days": t.hold_days,
        "mae": float(t.mae) if t.mae else None,
        "mfe": float(t.mfe) if t.mfe else None,
        "entry_rule_matched": t.entry_rule_matched,
        "exit_rule_matched": t.exit_rule_matched,
    }


def _curve_to_dict(p: BacktestEquityCurve) -> Dict[str, Any]:
    return {
        "date": p.date.isoformat(),
        "equity": float(p.equity),
        "cash": float(p.cash),
        "invested": float(p.invested),
        "open_positions": p.open_positions,
        "benchmark_equity": float(p.benchmark_equity) if p.benchmark_equity else None,
    }


# ---------------------------------------------------------------------------
# Create & queue a backtest run
# ---------------------------------------------------------------------------

def create_run(
    db: Session,
    payload: Dict[str, Any],
) -> Dict[str, Any]:
    """Persist a BacktestRun record in 'pending' state."""
    run = BacktestRun(
        strategy_id=payload.get("strategy_id"),
        strategy_snapshot=payload.get("strategy_snapshot", {}),
        symbols=payload["symbols"],
        start_date=date.fromisoformat(payload["start_date"]),
        end_date=date.fromisoformat(payload["end_date"]),
        initial_capital=Decimal(str(payload["initial_capital"])),
        commission_pct=Decimal(str(payload.get("commission_pct", "0.001"))),
        slippage_pct=Decimal(str(payload.get("slippage_pct", "0.001"))),
        benchmark_symbol=payload.get("benchmark_symbol"),
        position_sizing=payload.get("position_sizing", "fixed_pct"),
        position_size_pct=Decimal(str(payload["position_size_pct"])) if payload.get("position_size_pct") else None,
        max_open_positions=int(payload.get("max_open_positions", 10)),
        experiment_id=payload.get("experiment_id"),
        status="pending",
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return _run_to_dict(run)


# ---------------------------------------------------------------------------
# Execute a run (synchronous engine call)
# ---------------------------------------------------------------------------

def execute_run(
    db: Session,
    run_id: int,
    entry_rules: List[Dict[str, Any]],
    exit_rules: List[Dict[str, Any]],
    filter_rules: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Actually run the backtesting engine and persist results."""
    result = db.execute(select(BacktestRun).where(BacktestRun.id == run_id))
    run = result.scalar_one_or_none()
    if not run:
        raise ValueError(f"BacktestRun {run_id} not found")

    # Mark running
    run.status = "running"
    run.started_at = datetime.now(timezone.utc)
    db.commit()

    try:
        config = BacktestConfig(
            symbols=run.symbols,
            start_date=run.start_date,
            end_date=run.end_date,
            initial_capital=float(run.initial_capital),
            commission_pct=float(run.commission_pct),
            slippage_pct=float(run.slippage_pct),
            benchmark_symbol=run.benchmark_symbol,
            position_sizing=run.position_sizing,
            position_size_pct=float(run.position_size_pct) if run.position_size_pct else 0.10,
            max_open_positions=run.max_open_positions,
        )

        bt_result: BacktestResult = run_backtest(config, entry_rules, exit_rules, filter_rules)

        # Persist trades
        for t in bt_result.trades:
            trade = BacktestTrade(
                run_id=run.id,
                symbol=t.symbol,
                direction=t.direction,
                entry_date=t.entry_date,
                entry_price=Decimal(str(t.entry_price)),
                exit_date=t.exit_date,
                exit_price=Decimal(str(t.exit_price)) if t.exit_price else None,
                exit_reason=t.exit_reason,
                quantity=t.quantity,
                gross_pnl=Decimal(str(t.gross_pnl)) if t.gross_pnl is not None else None,
                commission=Decimal(str(t.commission)),
                slippage=Decimal(str(t.slippage)),
                net_pnl=Decimal(str(t.net_pnl)) if t.net_pnl is not None else None,
                return_pct=Decimal(str(t.return_pct)) if t.return_pct is not None else None,
                hold_days=t.hold_days,
                mae=Decimal(str(t.mae)) if t.mae is not None else None,
                mfe=Decimal(str(t.mfe)) if t.mfe is not None else None,
                entry_rule_matched=t.entry_rule_matched,
                exit_rule_matched=t.exit_rule_matched or "",
            )
            db.add(trade)

        # Persist equity curve
        for pt in bt_result.equity_curve:
            curve_pt = BacktestEquityCurve(
                run_id=run.id,
                date=pt.date,
                equity=Decimal(str(pt.equity)),
                cash=Decimal(str(pt.cash)),
                invested=Decimal(str(pt.invested)),
                open_positions=pt.open_positions,
                benchmark_equity=Decimal(str(pt.benchmark_equity)) if pt.benchmark_equity else None,
            )
            db.add(curve_pt)

        # Update run record
        run.status = "completed"
        run.completed_at = datetime.now(timezone.utc)
        run.metrics = bt_result.metrics
        run.risk_metrics = bt_result.risk_metrics
        run.benchmark_metrics = bt_result.benchmark_metrics
        run.total_trades = bt_result.total_trades
        db.commit()

    except Exception as exc:
        run.status = "failed"
        run.error_message = str(exc)[:1000]
        run.completed_at = datetime.now(timezone.utc)
        db.commit()
        raise

    return get_run(db, run_id, include_trades=False, include_curve=False)


# ---------------------------------------------------------------------------
# Retrieve
# ---------------------------------------------------------------------------

def get_run(
    db: Session,
    run_id: int,
    include_trades: bool = False,
    include_curve: bool = False,
) -> Optional[Dict[str, Any]]:
    opts = [selectinload(BacktestRun.strategy)]
    if include_trades:
        opts.append(selectinload(BacktestRun.trades))
    if include_curve:
        opts.append(selectinload(BacktestRun.equity_curve))
    stmt = select(BacktestRun).where(BacktestRun.id == run_id).options(*opts)
    result = db.execute(stmt)
    run = result.scalar_one_or_none()
    return _run_to_dict(run, include_trades, include_curve) if run else None


def list_runs(
    db: Session,
    strategy_id: Optional[int] = None,
    experiment_id: Optional[int] = None,
    limit: int = 50,
) -> List[Dict[str, Any]]:
    stmt = select(BacktestRun).order_by(BacktestRun.created_at.desc()).limit(limit)
    if strategy_id is not None:
        stmt = stmt.where(BacktestRun.strategy_id == strategy_id)
    if experiment_id is not None:
        stmt = stmt.where(BacktestRun.experiment_id == experiment_id)
    result = db.execute(stmt)
    return [_run_to_dict(r) for r in result.scalars().all()]


# ---------------------------------------------------------------------------
# Experiment management
# ---------------------------------------------------------------------------

def create_experiment(db: Session, name: str, description: str = "", tags: list = None) -> Dict[str, Any]:
    exp = StrategyExperiment(name=name, description=description, tags=tags or [])
    db.add(exp)
    db.commit()
    db.refresh(exp)
    return {"id": exp.id, "name": exp.name, "description": exp.description, "tags": exp.tags, "created_at": exp.created_at.isoformat()}


def list_experiments(db: Session) -> List[Dict[str, Any]]:
    result = db.execute(select(StrategyExperiment).order_by(StrategyExperiment.created_at.desc()))
    return [
        {"id": e.id, "name": e.name, "description": e.description, "tags": e.tags, "created_at": e.created_at.isoformat()}
        for e in result.scalars().all()
    ]


# ---------------------------------------------------------------------------
# Strategy comparison (runs side-by-side metrics)
# ---------------------------------------------------------------------------

def compare_runs(db: Session, run_ids: List[int]) -> List[Dict[str, Any]]:
    """Return metrics for each requested run_id for side-by-side comparison."""
    out = []
    for rid in run_ids:
        r = get_run(db, rid)
        if r:
            out.append(r)
    return out
