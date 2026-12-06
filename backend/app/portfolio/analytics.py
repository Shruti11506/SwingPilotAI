"""Performance analytics over CLOSED trades (section 11).

Win rate, profit factor, streaks and averages are computed ONLY from closed
trades — never from open positions — with the formulas stated in the result.
With too few trades the metrics are returned but flagged low-confidence, and an
empty history returns a defined empty state rather than misleading zeros.
"""

from dataclasses import dataclass, field
from datetime import date
from typing import Dict, List, Optional

from app.portfolio.lifecycle import CLOSED
from app.portfolio.money import ZERO, money
from app.portfolio.position import TradePosition

#: Below this many closed trades, win rate / profit factor are unreliable.
MIN_TRADES_FOR_CONFIDENCE = 10


@dataclass
class Performance:
    closed_trades: int = 0
    has_history: bool = False
    low_confidence: bool = True
    realized_pnl: object = ZERO
    gross_profit: object = ZERO
    gross_loss: object = ZERO            # positive magnitude of losses
    winning_trades: int = 0
    losing_trades: int = 0
    break_even_trades: int = 0
    win_rate_pct: Optional[float] = None
    loss_rate_pct: Optional[float] = None
    profit_factor: Optional[float] = None    # None when no losses yet
    average_win: Optional[object] = None
    average_loss: Optional[object] = None
    average_return_per_trade: Optional[object] = None
    best_trade: Optional[object] = None
    worst_trade: Optional[object] = None
    longest_winning_streak: int = 0
    longest_losing_streak: int = 0
    average_holding_days: Optional[float] = None
    monthly: List[dict] = field(default_factory=list)
    formula_notes: Dict[str, str] = field(default_factory=dict)
    note: str = ""


def _closed(positions: List[TradePosition]) -> List[TradePosition]:
    return [p for p in positions if p.status == CLOSED and p.total_exited > 0]


def performance(positions: List[TradePosition], *, as_of: Optional[date] = None) -> Performance:
    perf = Performance()
    closed = _closed(positions)
    perf.closed_trades = len(closed)
    perf.formula_notes = {
        "win_rate": "winning trades / closed trades",
        "profit_factor": "gross profit / gross loss (None until at least one loss)",
        "realized_pnl": "sum of net realized P&L over closed trades",
        "scope": "closed trades only; open positions are never counted",
    }
    if not closed:
        perf.note = "No closed trades yet. Performance metrics appear once trades are closed."
        return perf

    perf.has_history = True
    perf.low_confidence = len(closed) < MIN_TRADES_FOR_CONFIDENCE

    pnls = [(p, p.realized_pnl) for p in closed]
    realized = sum((v for _, v in pnls), ZERO)
    perf.realized_pnl = realized
    wins = [v for _, v in pnls if v > ZERO]
    losses = [v for _, v in pnls if v < ZERO]
    perf.winning_trades = len(wins)
    perf.losing_trades = len(losses)
    perf.break_even_trades = len(closed) - len(wins) - len(losses)
    perf.gross_profit = sum(wins, ZERO)
    perf.gross_loss = money(-sum(losses, ZERO))
    perf.win_rate_pct = round(len(wins) / len(closed) * 100, 2)
    perf.loss_rate_pct = round(len(losses) / len(closed) * 100, 2)
    perf.profit_factor = (round(float(perf.gross_profit / perf.gross_loss), 2)
                          if perf.gross_loss > ZERO else None)
    perf.average_win = money(perf.gross_profit / len(wins)) if wins else None
    perf.average_loss = money(-perf.gross_loss / len(losses)) if losses else None
    perf.average_return_per_trade = money(realized / len(closed))
    perf.best_trade = max((v for _, v in pnls))
    perf.worst_trade = min((v for _, v in pnls))

    # Streaks, in close-date order.
    ordered = sorted(closed, key=lambda p: (max((x.at for x in p.exits)) if p.exits else as_of or date.today()))
    win_streak = loss_streak = best_win = best_loss = 0
    for p in ordered:
        if p.realized_pnl > ZERO:
            win_streak += 1; loss_streak = 0
        elif p.realized_pnl < ZERO:
            loss_streak += 1; win_streak = 0
        else:
            win_streak = loss_streak = 0
        best_win = max(best_win, win_streak)
        best_loss = max(best_loss, loss_streak)
    perf.longest_winning_streak = best_win
    perf.longest_losing_streak = best_loss

    holds = [p.holding_days(as_of) for p in closed]
    holds = [h for h in holds if h is not None]
    perf.average_holding_days = round(sum(holds) / len(holds), 1) if holds else None

    # Monthly realized P&L, by close month.
    buckets: Dict[str, object] = {}
    for p in ordered:
        if not p.exits:
            continue
        key = max(x.at for x in p.exits).strftime("%Y-%m")
        buckets[key] = money(buckets.get(key, ZERO) + p.realized_pnl)
    perf.monthly = [{"month": k, "realized_pnl": float(v)} for k, v in sorted(buckets.items())]

    if perf.low_confidence:
        perf.note = (
            f"Only {len(closed)} closed trade(s). Win rate and profit factor are "
            "shown but are not yet statistically meaningful."
        )
    return perf
