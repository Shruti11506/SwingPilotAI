"""Daily and weekly loss limits, and remaining risk capacity (sections 8 and 9).

Loss limits are evaluated from realised closed trades (and optionally unrealised
P&L, if the active policy includes it) bucketed by exchange-session day and by
ISO week. The reset boundary is a real calendar boundary, so a limit does not
silently reset on a backend restart - it resets only when the day or week
actually turns, which the service computes from persisted trades.

When a limit is reached the engine returns a BLOCKED state with the reason;
nothing here forces or permits a trade on its own, it only reports capacity.
"""

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import List, Optional

from app.risk.inputs import ClosedTrade, PortfolioState
from app.risk.profile import RiskProfile

LOSS_STATES = ("ok", "warning", "blocked")


@dataclass
class LossLimit:
    period: str                      # "daily" | "weekly"
    window_start: date
    window_end: date
    realized_pnl: float = 0.0
    unrealized_pnl: Optional[float] = None
    loss_so_far: float = 0.0         # positive number = money lost
    limit_amount: float = 0.0
    utilization_pct: float = 0.0
    remaining_capacity: float = 0.0
    state: str = "ok"
    includes_unrealized: bool = False
    blocks_new_positions: bool = False
    reason: str = ""


def _week_bounds(day: date) -> tuple:
    """Monday-Sunday ISO week containing `day`."""
    start = day - timedelta(days=day.weekday())
    return start, start + timedelta(days=6)


def _evaluate(
    period: str,
    window_start: date,
    window_end: date,
    trades: List[ClosedTrade],
    unrealized: Optional[float],
    limit_amount: float,
    include_unrealized: bool,
) -> LossLimit:
    realized = round(
        sum(t.realized_pnl for t in trades if window_start <= t.closed_at <= window_end), 2
    )
    out = LossLimit(
        period=period, window_start=window_start, window_end=window_end,
        realized_pnl=realized, limit_amount=limit_amount,
        includes_unrealized=include_unrealized,
    )
    effective = realized
    if include_unrealized and unrealized is not None:
        out.unrealized_pnl = unrealized
        effective = round(realized + unrealized, 2)

    # Loss is only the negative part; a profitable period has zero loss used.
    out.loss_so_far = round(-effective, 2) if effective < 0 else 0.0
    out.utilization_pct = (
        round(out.loss_so_far / limit_amount * 100.0, 2) if limit_amount > 0 else 0.0
    )
    out.remaining_capacity = round(max(0.0, limit_amount - out.loss_so_far), 2)

    if out.loss_so_far >= limit_amount:
        out.state = "blocked"
        out.blocks_new_positions = True
        out.reason = (
            f"{period.capitalize()} loss of Rs {out.loss_so_far:,.2f} has reached the "
            f"Rs {limit_amount:,.2f} limit. New positions are blocked until the {period} "
            f"window resets on {(window_end + timedelta(days=1)).isoformat()}."
        )
    elif out.utilization_pct >= 80.0:
        out.state = "warning"
        out.reason = (
            f"{period.capitalize()} loss is at {out.utilization_pct:.0f}% of the "
            f"Rs {limit_amount:,.2f} limit."
        )
    else:
        out.reason = (
            f"{period.capitalize()} loss capacity: Rs {out.remaining_capacity:,.2f} of "
            f"Rs {limit_amount:,.2f} remaining."
        )
    return out


def evaluate_loss_limits(
    portfolio: PortfolioState,
    profile: RiskProfile,
    today: Optional[date] = None,
) -> List[LossLimit]:
    """Daily and weekly loss-limit states for the current session. Deterministic."""
    today = today or portfolio.as_of
    unrealized = portfolio.total_unrealized() if profile.include_unrealized_in_loss_limits else None

    daily = _evaluate(
        "daily", today, today, portfolio.closed_trades, unrealized,
        profile.max_daily_loss_amount, profile.include_unrealized_in_loss_limits,
    )
    week_start, week_end = _week_bounds(today)
    weekly = _evaluate(
        "weekly", week_start, week_end, portfolio.closed_trades, unrealized,
        profile.max_weekly_loss_amount, profile.include_unrealized_in_loss_limits,
    )
    return [daily, weekly]


def trading_blocked_by_losses(limits: List[LossLimit]) -> Optional[LossLimit]:
    """The first loss limit that blocks new positions, if any."""
    return next((limit for limit in limits if limit.blocks_new_positions), None)
