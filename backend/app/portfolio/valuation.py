"""Live position valuation from a quote map (section 9).

The engine never fetches. The service supplies a Quote per symbol (from the
existing market-data provider) and this applies it: it sets the mark, flags
stale or market-closed prices, and NEVER invents a price. A position with no
quote keeps current_price = None, so its unrealized P&L stays None, not zero.
Actual entry/exit prices are never overwritten — only the live mark changes.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional

from app.portfolio.money import ZERO, money
from app.portfolio.position import TradePosition


@dataclass
class Quote:
    symbol: str
    price: Optional[object] = None        # Decimal or None
    as_of: Optional[datetime] = None
    source: Optional[str] = None
    stale: bool = False
    available: bool = True
    reason: str = ""                       # why unavailable / stale


def mark_positions(positions: List[TradePosition], quotes: Dict[str, Quote]) -> None:
    """Apply quotes in place. Unknown or unavailable → mark stays None."""
    for p in positions:
        q = quotes.get(p.symbol)
        if q is None or not q.available or q.price is None:
            p.current_price = None
            p.price_source = (q.source if q else None)
            p.price_stale = True
            continue
        p.current_price = money(q.price)
        p.price_as_of = q.as_of
        p.price_source = q.source
        p.price_stale = q.stale


def _pct_away(a, b) -> Optional[float]:
    if a is None or b is None or a == ZERO:
        return None
    return round(float((b - a) / a) * 100, 2)


def valuation_view(position: TradePosition) -> dict:
    """Derived display numbers for one position: distances and current risk."""
    mark = position.current_price
    return {
        "symbol": position.symbol,
        "mark": float(mark) if mark is not None else None,
        "price_available": mark is not None,
        "price_stale": position.price_stale,
        "price_as_of": position.price_as_of.isoformat() if position.price_as_of else None,
        "price_source": position.price_source,
        "market_value": float(position.market_value) if position.market_value is not None else None,
        "unrealized_pnl": float(position.unrealized_pnl) if position.unrealized_pnl is not None else None,
        "return_pct": position.return_pct,
        "distance_to_stop_pct": _pct_away(mark, position.stop_loss) if mark is not None else None,
        "distance_to_target1_pct": _pct_away(mark, position.target1) if mark is not None else None,
        "current_risk": float(position.total_remaining_risk) if position.total_remaining_risk is not None else None,
        "stop_breached": position.stop_breached,
    }
