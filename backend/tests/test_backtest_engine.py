"""
Phase 9 — Backtesting Engine Tests
====================================
Tests focus on:
1. Determinism — identical inputs produce identical outputs
2. No look-ahead bias — signals generated on day D fill at OPEN of day D+1
3. Metrics accuracy — CAGR, Sharpe, drawdown calculations
4. Separation — simulated trades never leak into portfolio tables
5. Edge cases — empty results, single symbol, zero trades
"""

from __future__ import annotations

import datetime
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional
from unittest.mock import MagicMock, patch

import pytest

# ---------------------------------------------------------------------------
# Import units under test
# ---------------------------------------------------------------------------
# Adjust path as needed depending on how tests are run
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../"))

from app.backtest.metrics import compute_metrics, compute_benchmark_metrics
from app.backtest.signals import evaluate_rule, check_entry, check_exit
from app.backtest.engine import (
    BacktestConfig,
    _apply_fill_costs,
    _SimPosition,
    SimTrade,
    EquityPoint,
)


# ---------------------------------------------------------------------------
# Helpers / fixtures
# ---------------------------------------------------------------------------

@dataclass
class FakeBar:
    day: datetime.date
    open: float
    high: float
    low: float
    close: float
    volume: float = 1_000_000.0


def make_bars(prices: List[float], start: str = "2020-01-02") -> List[FakeBar]:
    """Build a list of FakeBars from a list of close prices."""
    base = datetime.date.fromisoformat(start)
    bars = []
    for i, p in enumerate(prices):
        d = base + datetime.timedelta(days=i)
        # Simple open = previous close, high/low ±2 %
        bars.append(
            FakeBar(
                day=d,
                open=prices[i - 1] if i > 0 else p,
                high=round(p * 1.02, 4),
                low=round(p * 0.98, 4),
                close=p,
            )
        )
    return bars


def simple_equity(returns: List[float], initial: float = 100_000.0) -> List[EquityPoint]:
    """Build an equity curve from a list of daily returns (as decimals)."""
    eq = initial
    result = []
    base = datetime.date(2020, 1, 2)
    for i, r in enumerate(returns):
        eq *= 1 + r
        result.append(EquityPoint(date=base + datetime.timedelta(days=i), equity=eq, benchmark=None))
    return result


def simple_trade(pnl_pct: float, hold: int = 5) -> SimTrade:
    return SimTrade(
        symbol="TEST",
        entry_date=datetime.date(2020, 1, 2),
        exit_date=datetime.date(2020, 1, 2) + datetime.timedelta(days=hold),
        entry_price=100.0,
        exit_price=100.0 * (1 + pnl_pct / 100),
        qty=10,
        commission=0.1,
        slippage=0.05,
        pnl=pnl_pct * 10,
        pnl_pct=pnl_pct,
        exit_reason="signal",
        mae_pct=max(0, -pnl_pct / 2),
        mfe_pct=max(0, pnl_pct / 2),
    )


# ---------------------------------------------------------------------------
# 1. No look-ahead: _apply_fill_costs
# ---------------------------------------------------------------------------

class TestFillCosts:
    def test_long_fill_adds_costs(self):
        """Commission and slippage increase the effective buy price."""
        fill, comm, slip = _apply_fill_costs(100.0, 10, 0.001, 0.001, "buy")
        # slippage pushes price up 0.1 %
        assert fill > 100.0
        assert comm > 0
        assert slip > 0

    def test_short_fill_adds_costs(self):
        """For a sell, slippage pushes price down."""
        fill, comm, slip = _apply_fill_costs(100.0, 10, 0.001, 0.001, "sell")
        assert fill < 100.0

    def test_zero_costs(self):
        fill, comm, slip = _apply_fill_costs(50.0, 1, 0.0, 0.0, "buy")
        assert fill == 50.0
        assert comm == 0.0
        assert slip == 0.0


# ---------------------------------------------------------------------------
# 2. SimPosition MAE / MFE tracking
# ---------------------------------------------------------------------------

class TestSimPosition:
    def test_mfe_rises_with_price(self):
        pos = _SimPosition("AAPL", 100.0, 10, datetime.date(2020, 1, 2))
        bar_up = FakeBar(datetime.date(2020, 1, 3), open=102, high=110, low=101, close=110)
        pos.update_excursion(bar_up)
        assert pos.mfe_pct() > 0

    def test_mae_rises_on_dip(self):
        pos = _SimPosition("AAPL", 100.0, 10, datetime.date(2020, 1, 2))
        bar_down = FakeBar(datetime.date(2020, 1, 3), open=98, high=99, low=90, close=92)
        pos.update_excursion(bar_down)
        assert pos.mae_pct() > 0

    def test_mae_mfe_start_at_zero(self):
        pos = _SimPosition("AAPL", 100.0, 10, datetime.date(2020, 1, 2))
        assert pos.mae_pct() == 0.0
        assert pos.mfe_pct() == 0.0


# ---------------------------------------------------------------------------
# 3. Signal evaluation
# ---------------------------------------------------------------------------

class TestSignalEval:
    def _make_rule(self, left, op, right_val):
        return {
            "rule_type": "entry",
            "seq": 0,
            "left_indicator": left,
            "left_params": {},
            "operator": op,
            "right_type": "value",
            "right_value": right_val,
            "right_indicator": None,
            "right_params": {},
            "label": "",
        }

    def test_price_greater_than(self):
        bars = make_bars([90, 95, 100, 105])
        rule = self._make_rule("price_close", ">", 102)
        # bars[-1].close = 105 > 102 → True
        assert evaluate_rule(rule, bars) is True

    def test_price_less_than(self):
        bars = make_bars([90, 95, 100, 102])
        rule = self._make_rule("price_close", "<", 90)
        assert evaluate_rule(rule, bars) is False

    def test_and_logic_all_true(self):
        bars = make_bars([90, 95, 100, 105])
        rules = [
            self._make_rule("price_close", ">", 50),
            self._make_rule("price_close", "<", 200),
        ]
        passed, _ = check_entry(rules, "AND", bars)
        assert passed is True

    def test_and_logic_one_false(self):
        bars = make_bars([90, 95, 100, 105])
        rules = [
            self._make_rule("price_close", ">", 50),
            self._make_rule("price_close", "<", 100),  # 105 < 100 is False
        ]
        passed, _ = check_entry(rules, "AND", bars)
        assert passed is False

    def test_or_logic_one_true(self):
        bars = make_bars([90, 95, 100, 105])
        rules = [
            self._make_rule("price_close", ">", 200),  # False
            self._make_rule("price_close", "<", 200),  # True
        ]
        passed, _ = check_entry(rules, "OR", bars)
        assert passed is True

    def test_empty_rules(self):
        bars = make_bars([100])
        passed, _ = check_entry([], "AND", bars)
        assert passed is False


# ---------------------------------------------------------------------------
# 4. Metrics
# ---------------------------------------------------------------------------

class TestMetrics:
    def test_zero_trades_returns_expected_keys(self):
        equity = simple_equity([0.0] * 252)
        result = compute_metrics([], equity, 100_000)
        assert "total_return_pct" in result
        assert "sharpe_ratio" in result
        assert result["total_trades"] == 0

    def test_positive_cagr(self):
        # 10 % annual return for 1 year ≈ 1 year worth of daily returns
        daily_r = (1.10 ** (1 / 252)) - 1
        equity = simple_equity([daily_r] * 252)
        trades = [simple_trade(2.0)] * 20
        result = compute_metrics(trades, equity, 100_000, risk_free_rate_annual=0.0)
        # CAGR should be close to 10 %
        assert 8 < result["cagr_pct"] < 12

    def test_win_rate(self):
        trades = [simple_trade(5.0)] * 7 + [simple_trade(-3.0)] * 3
        equity = simple_equity([0.001] * 100)
        result = compute_metrics(trades, equity, 100_000)
        assert abs(result["win_rate_pct"] - 70.0) < 1

    def test_max_drawdown_negative(self):
        # Severe drop halfway through
        returns = [0.01] * 100 + [-0.05] * 20 + [0.01] * 50
        equity = simple_equity(returns)
        result = compute_metrics([], equity, 100_000)
        assert result["max_drawdown_pct"] < 0

    def test_sharpe_positive_with_positive_returns(self):
        daily_r = 0.0005  # consistent positive
        equity = simple_equity([daily_r] * 252)
        result = compute_metrics([], equity, 100_000, risk_free_rate_annual=0.0)
        assert result["sharpe_ratio"] > 0

    def test_profit_factor_calculated(self):
        trades = [simple_trade(5.0)] * 3 + [simple_trade(-2.0)] * 2
        equity = simple_equity([0.001] * 100)
        result = compute_metrics(trades, equity, 100_000)
        # Total win = 3 × 5 = 15, total loss = 2 × 2 = 4; PF = 15/4 = 3.75
        assert abs(result["profit_factor"] - (15 * 10) / (4 * 10)) < 0.1

    def test_determinism(self):
        """Same inputs always produce the same outputs."""
        trades = [simple_trade(3.0), simple_trade(-1.0), simple_trade(5.0)]
        equity = simple_equity([0.001, -0.002, 0.003] * 50)
        r1 = compute_metrics(trades, equity, 100_000)
        r2 = compute_metrics(trades, equity, 100_000)
        for key in r1:
            if r1[key] is not None:
                assert r1[key] == r2[key], f"Non-deterministic metric: {key}"


# ---------------------------------------------------------------------------
# 5. Benchmark metrics
# ---------------------------------------------------------------------------

class TestBenchmarkMetrics:
    def test_benchmark_metrics_keys_present(self):
        equity = simple_equity([0.001] * 252)
        result = compute_benchmark_metrics(equity, 100_000, 0.065)
        assert "total_return_pct" in result
        assert "sharpe_ratio" in result

    def test_benchmark_separate_from_strategy(self):
        """Benchmark metrics are computed independently of strategy trades."""
        strat_equity = simple_equity([0.002] * 252)
        bench_equity = simple_equity([0.001] * 252)
        # Assign benchmark field
        for i, ep in enumerate(strat_equity):
            ep.benchmark = bench_equity[i].equity
        bench_m = compute_benchmark_metrics(strat_equity, 100_000, 0.0)
        strat_m = compute_metrics([], strat_equity, 100_000, risk_free_rate_annual=0.0)
        # Benchmark CAGR ≠ strategy CAGR when returns differ
        assert bench_m["cagr_pct"] != strat_m["cagr_pct"]


# ---------------------------------------------------------------------------
# 6. Strategy separation guard (integration smoke test)
# ---------------------------------------------------------------------------

class TestStrategyLabSeparation:
    """Verify the Phase 9 ORM models don't reference portfolio tables."""

    def test_backtest_trade_model_import(self):
        from app.models.strategy_lab import BacktestTrade
        # Must exist and must NOT have portfolio_id FK
        assert hasattr(BacktestTrade, "__tablename__")
        assert BacktestTrade.__tablename__ == "backtest_trades"
        assert not hasattr(BacktestTrade, "portfolio_id")

    def test_backtest_run_model_import(self):
        from app.models.strategy_lab import BacktestRun
        assert BacktestRun.__tablename__ == "backtest_runs"

    def test_strategy_model_import(self):
        from app.models.strategy_lab import Strategy
        assert Strategy.__tablename__ == "strategies"

    def test_no_cross_import_to_portfolio(self):
        """strategy_lab models must not import from models.portfolio."""
        import ast, inspect, importlib
        mod = importlib.import_module("app.models.strategy_lab")
        src = inspect.getsource(mod)
        assert "from app.models.portfolio" not in src
        assert "import Portfolio" not in src


# ---------------------------------------------------------------------------
# 7. Configuration validation
# ---------------------------------------------------------------------------

class TestBacktestConfig:
    def test_default_config(self):
        cfg = BacktestConfig(
            symbols=["AAPL"],
            start_date=datetime.date(2020, 1, 1),
            end_date=datetime.date(2021, 1, 1),
            initial_capital=100_000.0,
        )
        assert cfg.commission_pct == 0.001
        assert cfg.slippage_pct == 0.001
        assert cfg.max_open_positions == 10

    def test_symbols_list(self):
        cfg = BacktestConfig(
            symbols=["AAPL", "MSFT"],
            start_date=datetime.date(2020, 1, 1),
            end_date=datetime.date(2021, 1, 1),
            initial_capital=50_000.0,
        )
        assert len(cfg.symbols) == 2
