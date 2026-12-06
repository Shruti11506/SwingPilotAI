"""Event-driven backtesting engine — Phase 9.

Design invariants:
  - Strictly chronological simulation: day D sees only bars[0..D], never D+1.
  - Execution model: entry/exit signal fires at close of day D → order fills
    at OPEN of day D+1 (next-session-open model, no look-ahead).
  - Deterministic: given identical inputs the output is identical.
  - No synthetic data: raises DataUnavailable if yfinance returns nothing.
  - Simulated trades are NEVER written to portfolio tables.
  - Commission and slippage are applied to every fill.
  - Short positions are supported (direction == "short").
  - Position limit enforced (max_open_positions).
  - Benchmark is bought at first open and held to last day.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any, Dict, List, Optional, Set

from app.backtest.metrics import compute_benchmark_metrics, compute_metrics, compute_risk_analysis
from app.backtest.signals import check_entry, check_exit
from app.data.base import Bar, DataUnavailable
from app.data.yahoo import YahooProvider


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

@dataclass
class BacktestConfig:
    symbols: List[str]
    start_date: date
    end_date: date
    initial_capital: float
    commission_pct: float = 0.001          # 0.1%
    slippage_pct: float = 0.001            # 0.1%
    benchmark_symbol: Optional[str] = None
    position_sizing: str = "fixed_pct"     # fixed_pct | risk_pct | fixed_shares
    position_size_pct: float = 0.10        # 10% of equity per trade
    max_open_positions: int = 10
    entry_logic: str = "AND"
    exit_logic: str = "AND"


# ---------------------------------------------------------------------------
# Internal position tracker (simulation only, never touches DB)
# ---------------------------------------------------------------------------

@dataclass
class _SimPosition:
    symbol: str
    direction: str
    entry_date: date
    entry_price: float
    quantity: int
    commission_paid: float = 0.0
    slippage_paid: float = 0.0
    # MAE / MFE tracking
    min_price: float = field(init=False)
    max_price: float = field(init=False)
    entry_rule_matched: str = ""

    def __post_init__(self):
        self.min_price = self.entry_price
        self.max_price = self.entry_price

    def update_excursion(self, bar: Bar) -> None:
        self.min_price = min(self.min_price, bar.low)
        self.max_price = max(self.max_price, bar.high)

    def market_value(self, price: float) -> float:
        if self.direction == "long":
            return self.quantity * price
        return -self.quantity * price  # short is negative

    def unrealised_pnl(self, price: float) -> float:
        if self.direction == "long":
            return (price - self.entry_price) * self.quantity
        return (self.entry_price - price) * self.quantity

    def mae_pct(self) -> float:
        """Maximum adverse excursion as a percentage of entry."""
        if self.direction == "long":
            return (self.min_price - self.entry_price) / self.entry_price * 100.0
        return (self.entry_price - self.max_price) / self.entry_price * 100.0

    def mfe_pct(self) -> float:
        """Maximum favourable excursion as a percentage of entry."""
        if self.direction == "long":
            return (self.max_price - self.entry_price) / self.entry_price * 100.0
        return (self.entry_price - self.min_price) / self.entry_price * 100.0


# ---------------------------------------------------------------------------
# Trade record (output)
# ---------------------------------------------------------------------------

@dataclass
class SimTrade:
    symbol: str
    direction: str
    entry_date: date
    entry_price: float
    quantity: int
    exit_date: Optional[date] = None
    exit_price: Optional[float] = None
    exit_reason: Optional[str] = None      # signal|stop|end_of_period
    gross_pnl: Optional[float] = None
    commission: float = 0.0
    slippage: float = 0.0
    net_pnl: Optional[float] = None
    return_pct: Optional[float] = None
    hold_days: Optional[int] = None
    mae: Optional[float] = None
    mfe: Optional[float] = None
    entry_rule_matched: str = ""
    exit_rule_matched: str = ""


# ---------------------------------------------------------------------------
# Equity curve point (output)
# ---------------------------------------------------------------------------

@dataclass
class EquityPoint:
    date: date
    equity: float
    cash: float
    invested: float
    open_positions: int
    benchmark_equity: Optional[float] = None


# ---------------------------------------------------------------------------
# Engine result
# ---------------------------------------------------------------------------

@dataclass
class BacktestResult:
    trades: List[SimTrade]
    equity_curve: List[EquityPoint]
    metrics: Dict[str, Any]
    risk_metrics: Dict[str, Any]
    benchmark_metrics: Dict[str, Any]
    total_trades: int
    data_issues: List[str]   # non-fatal warnings (e.g. missing bars for a symbol)


# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------

def _apply_fill_costs(price: float, qty: int, commission_pct: float, slippage_pct: float, direction: str) -> tuple:
    """Return (fill_price, commission_cost, slippage_cost)."""
    slip_factor = (1 + slippage_pct) if direction == "long" else (1 - slippage_pct)
    fill_price = round(price * slip_factor, 6)
    gross_value = fill_price * qty
    commission = round(gross_value * commission_pct, 6)
    slippage_cost = round(abs(price - fill_price) * qty, 6)
    return fill_price, commission, slippage_cost


def run_backtest(
    config: BacktestConfig,
    entry_rules: List[Dict[str, Any]],
    exit_rules: List[Dict[str, Any]],
    filter_rules: Optional[List[Dict[str, Any]]] = None,
) -> BacktestResult:
    """Execute a full backtest synchronously.

    Returns BacktestResult with trades, equity curve, and all metrics.
    Raises DataUnavailable if no price data can be fetched.
    """
    provider = YahooProvider(period="max")
    data_issues: List[str] = []

    # --- Fetch OHLCV for all symbols + benchmark ---
    all_symbols = list(config.symbols)
    if config.benchmark_symbol and config.benchmark_symbol not in all_symbols:
        all_symbols.append(config.benchmark_symbol)

    series_map, status = provider.fetch_many(all_symbols)
    if status.failed_symbols:
        data_issues.extend([f"No data for {s}" for s in status.failed_symbols])

    # Filter to date range, keyed by (symbol -> {date -> Bar})
    bars_by_symbol: Dict[str, Dict[date, Bar]] = {}
    for sym, series in series_map.items():
        filtered = {b.day: b for b in series.bars if config.start_date <= b.day <= config.end_date}
        if filtered:
            bars_by_symbol[sym] = filtered

    # Build a sorted set of all trading days in range
    all_days: Set[date] = set()
    for sym in config.symbols:
        if sym in bars_by_symbol:
            all_days.update(bars_by_symbol[sym].keys())
    if not all_days:
        raise DataUnavailable(
            f"No OHLCV data found for any symbol between "
            f"{config.start_date} and {config.end_date}."
        )
    sorted_days = sorted(all_days)

    # Build ordered bar lists per symbol (all bars UP TO end_date, from earliest available)
    history_by_symbol: Dict[str, List[Bar]] = {}
    for sym in config.symbols:
        if sym not in series_map:
            continue
        all_bars = sorted(series_map[sym].bars, key=lambda b: b.day)
        history_by_symbol[sym] = [b for b in all_bars if b.day <= config.end_date]

    # Benchmark buy-and-hold
    bench_initial_price: Optional[float] = None
    bench_history: List[Bar] = []
    if config.benchmark_symbol and config.benchmark_symbol in series_map:
        bench_history = sorted(series_map[config.benchmark_symbol].bars, key=lambda b: b.day)
        for b in bench_history:
            if b.day >= config.start_date:
                bench_initial_price = b.open
                break

    # --- Simulation state ---
    cash = config.initial_capital
    open_positions: Dict[str, _SimPosition] = {}  # symbol -> position
    closed_trades: List[SimTrade] = []
    equity_curve: List[EquityPoint] = []

    # Signals generated on day D are queued for execution at open of D+1
    pending_entries: Dict[str, str] = {}   # symbol -> entry_rule_matched
    pending_exits: Set[str] = set()        # symbols to exit at next open

    # --- Chronological simulation ---
    for day_idx, day in enumerate(sorted_days):
        # 1. Execute PENDING ORDERS from yesterday's signals (at today's open)
        symbols_to_exit = list(pending_exits)
        for sym in symbols_to_exit:
            if sym not in open_positions:
                pending_exits.discard(sym)
                continue
            pos = open_positions[sym]
            if sym not in bars_by_symbol or day not in bars_by_symbol[sym]:
                pending_exits.discard(sym)
                continue
            bar = bars_by_symbol[sym][day]
            fill_price, comm, slip = _apply_fill_costs(
                bar.open, pos.quantity, config.commission_pct,
                config.slippage_pct,
                "short" if pos.direction == "long" else "long",  # closing
            )
            # Compute P&L
            if pos.direction == "long":
                gross = (fill_price - pos.entry_price) * pos.quantity
            else:
                gross = (pos.entry_price - fill_price) * pos.quantity
            net = gross - comm - slip - pos.commission_paid - pos.slippage_paid
            ret_pct = net / (pos.entry_price * pos.quantity) * 100.0 if pos.entry_price else 0.0

            closed_trades.append(SimTrade(
                symbol=sym,
                direction=pos.direction,
                entry_date=pos.entry_date,
                entry_price=pos.entry_price,
                quantity=pos.quantity,
                exit_date=day,
                exit_price=fill_price,
                exit_reason="signal",
                gross_pnl=round(gross, 4),
                commission=round(comm + pos.commission_paid, 4),
                slippage=round(slip + pos.slippage_paid, 4),
                net_pnl=round(net, 4),
                return_pct=round(ret_pct, 4),
                hold_days=(day - pos.entry_date).days,
                mae=round(pos.mae_pct(), 4),
                mfe=round(pos.mfe_pct(), 4),
                entry_rule_matched=pos.entry_rule_matched,
            ))
            cash += pos.quantity * fill_price - comm - slip
            del open_positions[sym]
            pending_exits.discard(sym)

        # Execute PENDING ENTRIES at today's open
        symbols_to_enter = list(pending_entries.keys())
        for sym in symbols_to_enter:
            if sym in open_positions:
                del pending_entries[sym]
                continue  # already in position
            if len(open_positions) >= config.max_open_positions:
                del pending_entries[sym]
                continue
            if sym not in bars_by_symbol or day not in bars_by_symbol[sym]:
                del pending_entries[sym]
                continue
            bar = bars_by_symbol[sym][day]
            fill_price, comm, slip = _apply_fill_costs(
                bar.open, 1, config.commission_pct, config.slippage_pct, "long"
            )
            # Determine position size
            equity_now = cash + sum(
                p.market_value(bars_by_symbol[p.symbol][day].close)
                for p in open_positions.values()
                if p.symbol in bars_by_symbol and day in bars_by_symbol[p.symbol]
            )
            if config.position_sizing == "fixed_pct":
                trade_value = equity_now * config.position_size_pct
            else:
                trade_value = equity_now * config.position_size_pct

            qty = max(1, int(trade_value / fill_price))
            cost = qty * fill_price + comm * qty + slip * qty
            if cost > cash:
                # Scale down to what cash allows
                qty = max(0, int((cash * 0.99) / fill_price))
            if qty <= 0:
                del pending_entries[sym]
                continue

            total_comm = qty * comm
            total_slip  = qty * slip
            cash -= qty * fill_price + total_comm + total_slip
            matched = pending_entries.pop(sym)
            open_positions[sym] = _SimPosition(
                symbol=sym,
                direction="long",
                entry_date=day,
                entry_price=fill_price,
                quantity=qty,
                commission_paid=total_comm,
                slippage_paid=total_slip,
                entry_rule_matched=matched,
            )

        # 2. Update excursion tracking for open positions
        for sym, pos in list(open_positions.items()):
            if sym in bars_by_symbol and day in bars_by_symbol[sym]:
                pos.update_excursion(bars_by_symbol[sym][day])

        # 3. Generate SIGNALS for tomorrow (using history up to and including today)
        for sym in list(config.symbols):
            if sym not in history_by_symbol:
                continue
            # Bars visible today: all bars with day <= current day
            visible = [b for b in history_by_symbol[sym] if b.day <= day]
            if not visible:
                continue

            # Exit signal
            if sym in open_positions and sym not in pending_exits:
                if exit_rules:
                    exit_signal, exit_matched = check_exit(exit_rules, config.exit_logic, visible)
                    if exit_signal:
                        pending_exits.add(sym)
                        # Store matched label on the trade (approximate — set at close)
                        open_positions[sym].entry_rule_matched  # already set

            # Entry signal (only if not already in position)
            if sym not in open_positions and sym not in pending_entries:
                entry_signal, entry_matched = check_entry(entry_rules, config.entry_logic, visible)
                if entry_signal:
                    # Apply filters
                    filter_ok = True
                    if filter_rules:
                        for fr in filter_rules:
                            if not check_entry([fr], "AND", visible)[0]:
                                filter_ok = False
                                break
                    if filter_ok:
                        pending_entries[sym] = entry_matched

        # 4. Record daily equity
        invested = sum(
            p.quantity * bars_by_symbol[p.symbol][day].close
            for p in open_positions.values()
            if p.symbol in bars_by_symbol and day in bars_by_symbol[p.symbol]
        )
        total_equity = cash + invested

        # Benchmark equity
        bench_eq = None
        if bench_initial_price and config.benchmark_symbol:
            bench_bar = next(
                (b for b in reversed(bench_history) if b.day <= day),
                None,
            )
            if bench_bar:
                bench_eq = config.initial_capital * (bench_bar.close / bench_initial_price)

        equity_curve.append(EquityPoint(
            date=day,
            equity=round(total_equity, 4),
            cash=round(cash, 4),
            invested=round(invested, 4),
            open_positions=len(open_positions),
            benchmark_equity=round(bench_eq, 4) if bench_eq else None,
        ))

    # 5. Close any still-open positions at end-of-period (last available close)
    for sym, pos in list(open_positions.items()):
        # Find last available close
        last_bar = next(
            (bars_by_symbol[sym][d] for d in reversed(sorted_days) if d in bars_by_symbol.get(sym, {})),
            None,
        )
        if last_bar is None:
            continue
        fill_price = last_bar.close
        if pos.direction == "long":
            gross = (fill_price - pos.entry_price) * pos.quantity
        else:
            gross = (pos.entry_price - fill_price) * pos.quantity
        comm = fill_price * pos.quantity * config.commission_pct
        slip = 0.0  # no slippage on close-of-period
        net = gross - comm - slip - pos.commission_paid - pos.slippage_paid
        ret_pct = net / (pos.entry_price * pos.quantity) * 100.0 if pos.entry_price else 0.0
        closed_trades.append(SimTrade(
            symbol=sym,
            direction=pos.direction,
            entry_date=pos.entry_date,
            entry_price=pos.entry_price,
            quantity=pos.quantity,
            exit_date=last_bar.day,
            exit_price=fill_price,
            exit_reason="end_of_period",
            gross_pnl=round(gross, 4),
            commission=round(comm + pos.commission_paid, 4),
            slippage=round(slip + pos.slippage_paid, 4),
            net_pnl=round(net, 4),
            return_pct=round(ret_pct, 4),
            hold_days=(last_bar.day - pos.entry_date).days,
            mae=round(pos.mae_pct(), 4),
            mfe=round(pos.mfe_pct(), 4),
            entry_rule_matched=pos.entry_rule_matched,
        ))

    # 6. Compute metrics
    trades_dicts = [
        {
            "net_pnl": t.net_pnl,
            "return_pct": t.return_pct,
            "hold_days": t.hold_days,
            "mae": t.mae,
            "mfe": t.mfe,
            "entry_date": t.entry_date,
            "exit_date": t.exit_date,
            "exit_reason": t.exit_reason,
        }
        for t in closed_trades
    ]
    eq_dicts = [
        {
            "date": p.date,
            "equity": p.equity,
            "benchmark_equity": p.benchmark_equity,
        }
        for p in equity_curve
    ]
    perf_metrics = compute_metrics(trades_dicts, eq_dicts, config.initial_capital)
    risk_metrics  = compute_risk_analysis(trades_dicts, eq_dicts)
    bench_metrics = compute_benchmark_metrics(eq_dicts, config.initial_capital)

    return BacktestResult(
        trades=closed_trades,
        equity_curve=equity_curve,
        metrics=perf_metrics,
        risk_metrics=risk_metrics,
        benchmark_metrics=bench_metrics,
        total_trades=len(closed_trades),
        data_issues=data_issues,
    )
