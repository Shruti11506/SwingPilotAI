"""Performance metric calculations for backtest results.

All calculations are deterministic pure Python — no pandas, no AI.
Inputs are raw trade records and equity curve points.  Every metric
is computed from the actual simulation data only.

Metrics returned:
  total_return_pct, cagr_pct, annualised_volatility_pct,
  sharpe_ratio, sortino_ratio, calmar_ratio,
  max_drawdown_pct, max_drawdown_duration_days,
  avg_drawdown_pct, avg_drawdown_duration_days,
  total_trades, winning_trades, losing_trades, win_rate_pct,
  avg_win_pct, avg_loss_pct, profit_factor,
  expectancy_pct, avg_hold_days, max_hold_days,
  avg_mae_pct, avg_mfe_pct,
  best_trade_pct, worst_trade_pct,
  consecutive_wins_max, consecutive_losses_max
"""

import math
from datetime import date
from typing import Any, Dict, List, Optional


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _mean(values: List[float]) -> Optional[float]:
    if not values:
        return None
    return sum(values) / len(values)


def _std(values: List[float]) -> Optional[float]:
    if len(values) < 2:
        return None
    m = sum(values) / len(values)
    variance = sum((v - m) ** 2 for v in values) / (len(values) - 1)
    return math.sqrt(variance)


def _years_between(start: date, end: date) -> float:
    return (end - start).days / 365.25


# ---------------------------------------------------------------------------
# Drawdown analysis
# ---------------------------------------------------------------------------

def _drawdown_series(equities: List[float]) -> List[float]:
    """Return a list of drawdown values (0 to -1 scale) for each point."""
    peak = equities[0] if equities else 1.0
    out = []
    for e in equities:
        if e > peak:
            peak = e
        dd = (e - peak) / peak if peak > 0 else 0.0
        out.append(dd)
    return out


def _max_drawdown(equities: List[float]) -> float:
    """Return the maximum drawdown as a negative fraction (e.g. -0.25)."""
    dd = _drawdown_series(equities)
    return min(dd) if dd else 0.0


def _drawdown_durations(equities: List[float], dates: List[date]) -> List[int]:
    """Return a list of drawdown durations (in days) for each drawdown period."""
    if not equities or len(equities) != len(dates):
        return []
    peak = equities[0]
    in_dd = False
    start_date = dates[0]
    durations = []
    for i, e in enumerate(equities):
        if e > peak:
            peak = e
            if in_dd:
                durations.append((dates[i] - start_date).days)
                in_dd = False
        elif e < peak and not in_dd:
            in_dd = True
            start_date = dates[i]
    if in_dd:
        durations.append((dates[-1] - start_date).days)
    return durations


# ---------------------------------------------------------------------------
# Primary metrics function
# ---------------------------------------------------------------------------

def compute_metrics(
    trades: List[Dict[str, Any]],
    equity_curve: List[Dict[str, Any]],  # [{date, equity, benchmark_equity}]
    initial_capital: float,
    risk_free_rate_annual: float = 0.065,  # Indian repo rate proxy
) -> Dict[str, Any]:
    """Compute all performance metrics.

    trades: list of dicts with keys:
        net_pnl, return_pct, hold_days, mae, mfe, entry_date, exit_date
    equity_curve: list of dicts with keys:
        date (date), equity (float), benchmark_equity (float | None)
    """
    # Closed trades only
    closed = [t for t in trades if t.get("exit_date") is not None]

    equities = [float(e["equity"]) for e in equity_curve]
    dates = [e["date"] for e in equity_curve]

    final_equity = equities[-1] if equities else initial_capital
    total_return_pct = (final_equity - initial_capital) / initial_capital * 100.0 if initial_capital else 0.0

    # CAGR
    cagr_pct = None
    if dates and len(dates) >= 2:
        yrs = _years_between(dates[0], dates[-1])
        if yrs > 0 and initial_capital > 0:
            cagr_pct = ((final_equity / initial_capital) ** (1.0 / yrs) - 1.0) * 100.0

    # Daily returns
    daily_returns = []
    for i in range(1, len(equities)):
        if equities[i - 1] > 0:
            daily_returns.append((equities[i] - equities[i - 1]) / equities[i - 1])

    # Annualised volatility
    vol_pct = None
    if daily_returns:
        s = _std(daily_returns)
        if s is not None:
            vol_pct = s * math.sqrt(252) * 100.0

    # Sharpe
    sharpe = None
    if daily_returns and vol_pct and vol_pct > 0:
        rf_daily = (1 + risk_free_rate_annual) ** (1 / 252) - 1
        excess = [r - rf_daily for r in daily_returns]
        mean_excess = sum(excess) / len(excess)
        s = _std(excess)
        if s and s > 0:
            sharpe = round(mean_excess / s * math.sqrt(252), 4)

    # Sortino (downside deviation)
    sortino = None
    if daily_returns:
        rf_daily = (1 + risk_free_rate_annual) ** (1 / 252) - 1
        down = [(r - rf_daily) for r in daily_returns if r < rf_daily]
        if down:
            downside_std = math.sqrt(sum(d ** 2 for d in down) / len(down)) * math.sqrt(252)
            mean_excess_ann = (sum(daily_returns) / len(daily_returns) - rf_daily) * 252
            if downside_std > 0:
                sortino = round(mean_excess_ann / downside_std, 4)

    # Drawdown
    max_dd = _max_drawdown(equities)
    max_dd_pct = max_dd * 100.0

    dd_durations = _drawdown_durations(equities, dates)
    max_dd_duration = max(dd_durations) if dd_durations else 0
    avg_dd_duration = int(_mean(dd_durations)) if dd_durations else 0

    dd_series = _drawdown_series(equities)
    dd_non_zero = [d * 100.0 for d in dd_series if d < 0]
    avg_dd_pct = _mean(dd_non_zero) or 0.0

    # Calmar
    calmar = None
    if cagr_pct is not None and max_dd_pct < 0:
        calmar = round(cagr_pct / abs(max_dd_pct), 4)

    # Trade stats
    total_trades = len(closed)
    wins = [t for t in closed if (t.get("net_pnl") or 0) > 0]
    losses = [t for t in closed if (t.get("net_pnl") or 0) < 0]
    winning_trades = len(wins)
    losing_trades = len(losses)
    win_rate_pct = (winning_trades / total_trades * 100.0) if total_trades else 0.0

    win_pcts = [float(t["return_pct"]) for t in wins if t.get("return_pct") is not None]
    loss_pcts = [float(t["return_pct"]) for t in losses if t.get("return_pct") is not None]
    avg_win_pct = _mean(win_pcts) or 0.0
    avg_loss_pct = _mean(loss_pcts) or 0.0

    gross_wins = sum(float(t["net_pnl"]) for t in wins if t.get("net_pnl"))
    gross_losses = abs(sum(float(t["net_pnl"]) for t in losses if t.get("net_pnl")))
    profit_factor = round(gross_wins / gross_losses, 4) if gross_losses > 0 else None

    all_pcts = [float(t["return_pct"]) for t in closed if t.get("return_pct") is not None]
    expectancy_pct = _mean(all_pcts) or 0.0

    hold_days = [t["hold_days"] for t in closed if t.get("hold_days") is not None]
    avg_hold = _mean(hold_days)
    max_hold = max(hold_days) if hold_days else None

    mae_vals = [float(t["mae"]) for t in closed if t.get("mae") is not None]
    mfe_vals = [float(t["mfe"]) for t in closed if t.get("mfe") is not None]
    avg_mae = _mean(mae_vals) or 0.0
    avg_mfe = _mean(mfe_vals) or 0.0

    best_trade  = max(all_pcts) if all_pcts else None
    worst_trade = min(all_pcts) if all_pcts else None

    # Consecutive wins/losses
    max_consec_wins = max_consec_losses = 0
    cur_w = cur_l = 0
    for t in closed:
        pnl = t.get("net_pnl") or 0
        if pnl > 0:
            cur_w += 1
            cur_l = 0
        elif pnl < 0:
            cur_l += 1
            cur_w = 0
        else:
            cur_w = cur_l = 0
        max_consec_wins   = max(max_consec_wins, cur_w)
        max_consec_losses = max(max_consec_losses, cur_l)

    return {
        "total_return_pct": round(total_return_pct, 4),
        "cagr_pct": round(cagr_pct, 4) if cagr_pct is not None else None,
        "annualised_volatility_pct": round(vol_pct, 4) if vol_pct else None,
        "sharpe_ratio": sharpe,
        "sortino_ratio": sortino,
        "calmar_ratio": calmar,
        "max_drawdown_pct": round(max_dd_pct, 4),
        "max_drawdown_duration_days": max_dd_duration,
        "avg_drawdown_pct": round(avg_dd_pct, 4),
        "avg_drawdown_duration_days": avg_dd_duration,
        "total_trades": total_trades,
        "winning_trades": winning_trades,
        "losing_trades": losing_trades,
        "win_rate_pct": round(win_rate_pct, 4),
        "avg_win_pct": round(avg_win_pct, 4),
        "avg_loss_pct": round(avg_loss_pct, 4),
        "profit_factor": profit_factor,
        "expectancy_pct": round(expectancy_pct, 4),
        "avg_hold_days": round(avg_hold, 2) if avg_hold else None,
        "max_hold_days": max_hold,
        "avg_mae_pct": round(avg_mae, 4),
        "avg_mfe_pct": round(avg_mfe, 4),
        "best_trade_pct": round(best_trade, 4) if best_trade is not None else None,
        "worst_trade_pct": round(worst_trade, 4) if worst_trade is not None else None,
        "consecutive_wins_max": max_consec_wins,
        "consecutive_losses_max": max_consec_losses,
    }


def compute_benchmark_metrics(
    equity_curve: List[Dict[str, Any]],
    initial_capital: float,
    risk_free_rate_annual: float = 0.065,
) -> Dict[str, Any]:
    """Compute the same set of metrics for the benchmark buy-and-hold."""
    bench_equities = [float(e["benchmark_equity"]) for e in equity_curve if e.get("benchmark_equity") is not None]
    if not bench_equities:
        return {}
    # Reuse compute_metrics with zero trades
    bench_curve = [
        {"date": e["date"], "equity": float(e["benchmark_equity"])}
        for e in equity_curve
        if e.get("benchmark_equity") is not None
    ]
    return compute_metrics([], bench_curve, initial_capital, risk_free_rate_annual)


def compute_risk_analysis(
    trades: List[Dict[str, Any]],
    equity_curve: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Additional risk analysis: losing streaks, regime performance."""
    closed = [t for t in trades if t.get("exit_date") is not None]

    # Losing streak analysis
    streaks = []
    cur_streak = []
    for t in closed:
        pnl = t.get("net_pnl") or 0
        if pnl < 0:
            cur_streak.append(float(pnl))
        else:
            if cur_streak:
                streaks.append(cur_streak)
                cur_streak = []
    if cur_streak:
        streaks.append(cur_streak)

    worst_streak_pnl = min(sum(s) for s in streaks) if streaks else 0.0
    longest_streak   = max(len(s) for s in streaks) if streaks else 0

    # Monthly returns
    monthly: Dict[str, List[float]] = {}
    equities = [float(e["equity"]) for e in equity_curve]
    dates    = [e["date"] for e in equity_curve]
    for i in range(1, len(equities)):
        key = f"{dates[i].year}-{dates[i].month:02d}"
        if equities[i - 1] > 0:
            monthly.setdefault(key, []).append((equities[i] - equities[i - 1]) / equities[i - 1])

    monthly_returns = {k: round(sum(v) * 100.0, 4) for k, v in monthly.items()}

    # Win rate by exit reason
    exit_stats: Dict[str, Dict[str, int]] = {}
    for t in closed:
        reason = t.get("exit_reason") or "unknown"
        pnl = t.get("net_pnl") or 0
        exit_stats.setdefault(reason, {"wins": 0, "losses": 0})
        if pnl > 0:
            exit_stats[reason]["wins"] += 1
        else:
            exit_stats[reason]["losses"] += 1

    return {
        "worst_losing_streak_pnl": round(worst_streak_pnl, 4),
        "longest_losing_streak_trades": longest_streak,
        "monthly_returns": monthly_returns,
        "exit_reason_breakdown": exit_stats,
    }
