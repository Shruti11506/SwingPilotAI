"""Statistical helpers for journal analytics — no DB, no pandas, pure stdlib."""

from __future__ import annotations

import math
from typing import List, Optional, Sequence


def _safe_div(a: float, b: float, default: float = 0.0) -> float:
    return a / b if b else default


def win_rate(outcomes: Sequence[str]) -> float:
    """Return win-rate [0,1] over a sequence of 'win'/'loss'/'breakeven' strings."""
    wins = sum(1 for o in outcomes if o == "win")
    closed = sum(1 for o in outcomes if o in ("win", "loss", "breakeven"))
    return _safe_div(wins, closed)


def avg_r_multiple(r_multiples: Sequence[Optional[float]]) -> float:
    vals = [r for r in r_multiples if r is not None]
    return _safe_div(sum(vals), len(vals)) if vals else 0.0


def profit_factor(pnls: Sequence[float]) -> float:
    gross_profit = sum(p for p in pnls if p > 0)
    gross_loss = abs(sum(p for p in pnls if p < 0))
    return _safe_div(gross_profit, gross_loss, default=float("inf") if gross_profit else 0.0)


def expectancy(pnls: Sequence[float], outcomes: Sequence[str]) -> float:
    """Average P&L per closed trade (expectancy in dollar terms)."""
    closed_pnls = [p for p, o in zip(pnls, outcomes) if o in ("win", "loss", "breakeven")]
    return _safe_div(sum(closed_pnls), len(closed_pnls)) if closed_pnls else 0.0


def sharpe_ratio(pnls: Sequence[float], risk_free: float = 0.0) -> float:
    if len(pnls) < 2:
        return 0.0
    mean = sum(pnls) / len(pnls)
    variance = sum((p - mean) ** 2 for p in pnls) / (len(pnls) - 1)
    std = math.sqrt(variance)
    return _safe_div(mean - risk_free, std)


def max_drawdown_pct(cumulative_pnls: Sequence[float]) -> float:
    """Max drawdown as a positive fraction of peak equity (0 → no drawdown)."""
    peak = 0.0
    max_dd = 0.0
    for cum in cumulative_pnls:
        if cum > peak:
            peak = cum
        dd = _safe_div(peak - cum, peak) if peak > 0 else 0.0
        if dd > max_dd:
            max_dd = dd
    return max_dd


def streak(outcomes: Sequence[str]) -> dict:
    """Return current streak and best/worst streak lengths."""
    if not outcomes:
        return {"current": 0, "current_type": None, "best_win": 0, "worst_loss": 0}
    cur_type = outcomes[-1] if outcomes[-1] in ("win", "loss") else None
    cur = 0
    best_win = 0
    worst_loss = 0
    run = 0
    run_type: Optional[str] = None
    for o in reversed(outcomes):
        t = o if o in ("win", "loss") else None
        if t == cur_type and cur == 0:
            cur += 1
        # forward pass for best/worst
    run = 0
    run_type = None
    for o in outcomes:
        t = o if o in ("win", "loss") else None
        if t == run_type:
            run += 1
        else:
            run = 1
            run_type = t
        if run_type == "win" and run > best_win:
            best_win = run
        if run_type == "loss" and run > worst_loss:
            worst_loss = run
    # current streak (from end)
    run = 0
    run_type = None
    for o in reversed(outcomes):
        t = o if o in ("win", "loss") else None
        if run == 0:
            run_type = t
        if t == run_type:
            run += 1
        else:
            break
    return {
        "current": run,
        "current_type": run_type,
        "best_win": best_win,
        "worst_loss": worst_loss,
    }


def by_dimension(
    entries: List[dict], dimension: str, pnl_key: str = "pnl", outcome_key: str = "outcome"
) -> List[dict]:
    """Group entries by a string dimension and return performance per bucket."""
    groups: dict[str, list] = {}
    for e in entries:
        key = e.get(dimension) or "unknown"
        groups.setdefault(key, []).append(e)
    result = []
    for dim_val, es in sorted(groups.items()):
        pnls = [float(e[pnl_key]) for e in es if e.get(pnl_key) is not None]
        outcomes = [e.get(outcome_key, "") for e in es]
        result.append(
            {
                "dimension": dimension,
                "value": dim_val,
                "count": len(es),
                "win_rate": round(win_rate(outcomes), 4),
                "total_pnl": round(sum(pnls), 4),
                "avg_pnl": round(_safe_div(sum(pnls), len(pnls)), 4),
                "profit_factor": round(profit_factor(pnls), 4),
            }
        )
    return result
