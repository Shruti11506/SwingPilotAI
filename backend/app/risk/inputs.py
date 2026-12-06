"""Inputs the Phase 7 risk engines consume (sections 4, 5 and 15).

Positions and portfolio state are plain dataclasses filled by the service from
whatever the user has recorded. Every engine reads these and never fetches, so
the risk arithmetic is deterministic and fully testable in isolation.

A field that is not known is None, and the engines treat None as "unknown",
never as a convenient zero. A long position whose current price sits below its
stop is a stop BREACH, not a position that can still be exited at the stop -
the portfolio engine flags it rather than pretending the planned loss still
holds.
"""

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Dict, List, Optional

POSITION_STATUSES = ("open", "pending", "closed")


@dataclass
class Position:
    """One held or proposed position. Prices in rupees, quantity in shares."""

    symbol: str
    quantity: int
    entry_price: float
    stop_loss: Optional[float] = None
    target1: Optional[float] = None
    target2: Optional[float] = None
    current_price: Optional[float] = None
    sector: Optional[str] = None
    direction: str = "long"
    status: str = "open"
    opened_at: Optional[date] = None

    @property
    def price_now(self) -> float:
        """Best available mark: current price, else entry. Never invented."""
        return self.current_price if self.current_price is not None else self.entry_price

    @property
    def capital_deployed(self) -> float:
        return round(self.quantity * self.entry_price, 2)

    @property
    def market_value(self) -> float:
        return round(self.quantity * self.price_now, 2)

    @property
    def unrealized_pnl(self) -> Optional[float]:
        if self.current_price is None:
            return None
        delta = self.current_price - self.entry_price
        if self.direction == "short":
            delta = -delta
        return round(self.quantity * delta, 2)

    @property
    def stop_breached(self) -> Optional[bool]:
        """True when price has already passed the stop. None if either is absent."""
        if self.stop_loss is None or self.current_price is None:
            return None
        if self.direction == "long":
            return self.current_price < self.stop_loss
        return self.current_price > self.stop_loss

    def risk_at_stop(self) -> Optional[float]:
        """Remaining risk from CURRENT price to the stop, not the original risk.

        For an open long whose price has risen, the money still exposed to the
        stop is smaller than the original trade risk; for one that has fallen
        toward the stop it is smaller too. When the stop is already breached the
        remaining-to-stop risk is zero but gap risk is live - that is the
        portfolio engine's job to surface, not this method's to hide.
        """
        if self.stop_loss is None:
            return None
        reference = self.price_now
        if self.direction == "long":
            per_share = max(0.0, reference - self.stop_loss)
        else:
            per_share = max(0.0, self.stop_loss - reference)
        return round(self.quantity * per_share, 2)

    def original_risk(self) -> Optional[float]:
        """Risk measured from the ENTRY to the stop - the trade's initial risk."""
        if self.stop_loss is None:
            return None
        if self.direction == "long":
            per_share = max(0.0, self.entry_price - self.stop_loss)
        else:
            per_share = max(0.0, self.stop_loss - self.entry_price)
        return round(self.quantity * per_share, 2)


@dataclass
class ClosedTrade:
    """A realised result, for loss-limit and drawdown tracking."""

    symbol: str
    realized_pnl: float
    closed_at: date
    sector: Optional[str] = None


@dataclass
class EquityPoint:
    """One equity observation, for drawdown tracking."""

    at: date
    equity: float


@dataclass
class PortfolioState:
    """Everything the portfolio and loss engines need. Filled by the service."""

    positions: List[Position] = field(default_factory=list)
    closed_trades: List[ClosedTrade] = field(default_factory=list)
    equity_curve: List[EquityPoint] = field(default_factory=list)
    #: Historical peak equity, if recorded separately from the curve.
    peak_equity: Optional[float] = None
    #: Capital the portfolio started from, for drawdown from inception.
    initial_capital: Optional[float] = None
    as_of: date = field(default_factory=lambda: datetime.now(timezone.utc).date())

    @property
    def open_positions(self) -> List[Position]:
        return [p for p in self.positions if p.status == "open"]

    def total_deployed(self) -> float:
        return round(sum(p.capital_deployed for p in self.open_positions), 2)

    def total_market_value(self) -> float:
        return round(sum(p.market_value for p in self.open_positions), 2)

    def total_unrealized(self) -> Optional[float]:
        values = [p.unrealized_pnl for p in self.open_positions if p.unrealized_pnl is not None]
        if not values:
            return None if self.open_positions else 0.0
        return round(sum(values), 2)


@dataclass
class LiquidityInfo:
    """Tradability of a candidate, separate from Phase 4's volume analysis."""

    avg_traded_value_20d: Optional[float] = None
    unavailable_reason: Optional[str] = None


@dataclass
class EventInfo:
    """Upcoming-event context the risk policy may act on."""

    days_to_event: Optional[int] = None
    title: Optional[str] = None
    unavailable: bool = False


@dataclass
class TradeProposal:
    """A proposed trade the risk engine sizes and assesses.

    Normally built from a Phase 6 trade plan, but it is a plain object so the
    sizing calculator and the API can also be driven by hand-entered levels.
    """

    symbol: str
    entry_price: float
    stop_loss: float
    target1: Optional[float] = None
    target2: Optional[float] = None
    direction: str = "long"
    sector: Optional[str] = None
    requested_quantity: Optional[int] = None
    liquidity: LiquidityInfo = field(default_factory=LiquidityInfo)
    event: EventInfo = field(default_factory=EventInfo)
    #: Phase 6 context, carried for the assessment report (never re-derived here).
    decision: Optional[str] = None
    opportunity_score: Optional[float] = None
    risk_reward: Optional[float] = None
    name: Optional[str] = None

    @property
    def risk_per_share(self) -> Optional[float]:
        """Entry-to-stop distance. None if the levels are illogical for the side."""
        if self.direction == "long":
            per_share = self.entry_price - self.stop_loss
        else:
            per_share = self.stop_loss - self.entry_price
        return round(per_share, 2) if per_share > 0 else None
