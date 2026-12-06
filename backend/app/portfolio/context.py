"""Portfolio-aware AI context (section 13).

Assembles a structured snapshot the FUTURE Orchestrator can query as a tool:
open positions, capital, exposure, current risk, active stops/targets, recent
trades, performance and current restrictions. It is data assembly only — no
conversational AI, no recommendations. Everything here is already computed by
the other engines; this just shapes it for an agent.
"""

from dataclasses import dataclass, field
from datetime import date
from typing import Dict, List, Optional

from app.portfolio.accounting import CapitalAccount
from app.portfolio.analytics import Performance
from app.portfolio.money import ZERO, money
from app.portfolio.position import TradePosition
from app.portfolio.valuation import valuation_view


def _exposure_by_sector(open_positions: List[TradePosition]) -> List[dict]:
    totals: Dict[str, object] = {}
    for p in open_positions:
        mv = p.market_value if p.market_value is not None else p.invested_amount
        sector = p.sector or "Unclassified"
        totals[sector] = money(totals.get(sector, ZERO) + (mv or ZERO))
    return [{"sector": s, "value": float(v)} for s, v in sorted(totals.items(), key=lambda kv: -kv[1])]


@dataclass
class PortfolioContext:
    as_of: Optional[str] = None
    capital: dict = field(default_factory=dict)
    open_positions: List[dict] = field(default_factory=list)
    sector_exposure: List[dict] = field(default_factory=list)
    positions_near_stop: List[dict] = field(default_factory=list)
    active_stops: List[dict] = field(default_factory=list)
    recent_trades: List[dict] = field(default_factory=list)
    performance: dict = field(default_factory=dict)
    restrictions: List[str] = field(default_factory=list)
    note: str = (
        "Structured portfolio facts for an agent to reason over. Figures are "
        "records of actual/recorded trades, not advice, and not a prediction."
    )


def build_context(
    account: CapitalAccount,
    open_positions: List[TradePosition],
    closed_positions: List[TradePosition],
    perf: Performance,
    *,
    near_stop_pct: float = 3.0,
    restrictions: Optional[List[str]] = None,
    as_of: Optional[date] = None,
) -> PortfolioContext:
    ctx = PortfolioContext(as_of=as_of.isoformat() if as_of else None)
    ctx.capital = {
        "available_cash": float(account.available_cash),
        "invested_capital": float(account.invested_capital),
        "reserved_capital": float(account.reserved_capital),
        "realized_pnl": float(account.realized_pnl),
        "unrealized_pnl": None if account.unrealized_pnl is None else float(account.unrealized_pnl),
        "total_equity": None if account.total_equity is None else float(account.total_equity),
        "capital_utilization_pct": account.capital_utilization_pct,
    }
    ctx.open_positions = [valuation_view(p) for p in open_positions]
    ctx.sector_exposure = _exposure_by_sector(open_positions)

    for p in open_positions:
        v = valuation_view(p)
        d = v["distance_to_stop_pct"]
        if d is not None and 0 <= d <= near_stop_pct:
            ctx.positions_near_stop.append({"symbol": p.symbol, "distance_to_stop_pct": d})
        if p.stop_loss is not None:
            ctx.active_stops.append({
                "symbol": p.symbol, "stop_loss": float(p.stop_loss),
                "current_risk": float(p.total_remaining_risk) if p.total_remaining_risk is not None else None,
            })

    recent = sorted(closed_positions, key=lambda p: (max((x.at for x in p.exits)) if p.exits else date.min),
                    reverse=True)[:10]
    ctx.recent_trades = [{
        "symbol": p.symbol,
        "realized_pnl": float(p.realized_pnl),
        "holding_days": p.holding_days(as_of),
        "setup_type": p.setup_type or None,
        "source": p.source,
    } for p in recent]

    ctx.performance = {
        "closed_trades": perf.closed_trades,
        "win_rate_pct": perf.win_rate_pct,
        "profit_factor": perf.profit_factor,
        "realized_pnl": float(perf.realized_pnl),
        "low_confidence": perf.low_confidence,
    }
    ctx.restrictions = restrictions or []
    return ctx
