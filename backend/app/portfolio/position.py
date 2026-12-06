"""Position model and its deterministic math (sections 4, 7, 8).

A TradePosition is the weighted-average-cost record of one stock: a list of
entry fills and exit fills, the current stop and targets, and the trade's
provenance. Every money figure is Decimal. Realized P&L uses weighted-average
cost; unrealized P&L needs a current price and is None (not zero) without one.
Charges are carried on each fill so this module never has to fetch or estimate
them — the service computes charges and the arithmetic here stays pure.
"""

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import List, Optional

from app.portfolio.lifecycle import ACTIVE, CLOSED, OPEN, PLANNED
from app.portfolio.money import D, ZERO, money, price

LONG = "long"
SHORT = "short"


@dataclass
class EntryFill:
    """One buy (or, for a short, one sell-to-open)."""
    quantity: int
    price: object               # Decimal
    at: datetime
    charges: object = ZERO      # Decimal, statutory cost of this fill
    idempotency_key: str = ""
    note: str = ""

    def __post_init__(self) -> None:
        if self.quantity <= 0:
            raise ValueError("entry quantity must be positive")
        self.price = price(self.price)
        self.charges = money(self.charges)

    @property
    def value(self):
        return money(D(self.quantity) * self.price)


@dataclass
class ExitFill:
    """One sell (or buy-to-cover), reducing the remaining quantity."""
    quantity: int
    price: object               # Decimal
    at: datetime
    charges: object = ZERO
    reason: str = "manual"
    idempotency_key: str = ""
    note: str = ""

    def __post_init__(self) -> None:
        if self.quantity <= 0:
            raise ValueError("exit quantity must be positive")
        self.price = price(self.price)
        self.charges = money(self.charges)

    @property
    def value(self):
        return money(D(self.quantity) * self.price)


@dataclass
class TradePosition:
    """A lifecycle position built from its fills. Source of truth for one stock."""

    symbol: str
    exchange: str = "NSE"
    name: Optional[str] = None
    sector: Optional[str] = None
    direction: str = LONG
    status: str = OPEN

    entries: List[EntryFill] = field(default_factory=list)
    exits: List[ExitFill] = field(default_factory=list)

    original_stop: Optional[object] = None      # Decimal
    stop_loss: Optional[object] = None          # Decimal (current)
    original_target1: Optional[object] = None
    original_target2: Optional[object] = None
    target1: Optional[object] = None
    target2: Optional[object] = None

    current_price: Optional[object] = None       # Decimal, mark; None if unknown
    price_as_of: Optional[datetime] = None
    price_source: Optional[str] = None
    price_stale: bool = False

    opened_at: Optional[datetime] = None
    last_updated: Optional[datetime] = None

    # provenance / journal-lite
    source: str = "manual"                       # "ai_plan" | "manual"
    plan_ref: Optional[dict] = None
    thesis: str = ""
    entry_rationale: str = ""
    setup_type: str = ""
    notes: str = ""

    position_id: Optional[int] = None

    # ---- quantities -------------------------------------------------------
    @property
    def total_bought(self) -> int:
        return sum(e.quantity for e in self.entries)

    @property
    def total_exited(self) -> int:
        return sum(x.quantity for x in self.exits)

    @property
    def remaining_quantity(self) -> int:
        return self.total_bought - self.total_exited

    @property
    def is_active(self) -> bool:
        return self.status in ACTIVE and self.remaining_quantity > 0

    # ---- cost basis -------------------------------------------------------
    @property
    def average_entry_price(self):
        """Weighted-average entry price (Decimal, 4dp). None with no entries."""
        if self.total_bought == 0:
            return None
        gross = sum((e.value for e in self.entries), ZERO)
        return price(gross / D(self.total_bought))

    @property
    def invested_amount(self):
        """Cost basis of the REMAINING shares (Decimal)."""
        avg = self.average_entry_price
        if avg is None:
            return ZERO
        return money(D(self.remaining_quantity) * avg)

    @property
    def entry_charges_total(self):
        return sum((e.charges for e in self.entries), ZERO)

    @property
    def exit_charges_total(self):
        return sum((x.charges for x in self.exits), ZERO)

    @property
    def total_charges(self):
        return money(self.entry_charges_total + self.exit_charges_total)

    # ---- P&L --------------------------------------------------------------
    def _directional_delta(self, exit_price, avg):
        delta = exit_price - avg
        return delta if self.direction == LONG else -delta

    @property
    def realized_pnl_gross(self):
        """Weighted-average-cost realized P&L over exited shares (pre-charge)."""
        avg = self.average_entry_price
        if avg is None or not self.exits:
            return ZERO
        total = ZERO
        for x in self.exits:
            total = money(total + D(x.quantity) * self._directional_delta(x.price, avg))
        return total

    @property
    def realized_pnl(self):
        """Net realized P&L: gross, less exit charges and the entry charges
        attributable to the exited fraction (full round trip when fully closed)."""
        if self.total_bought == 0 or not self.exits:
            return ZERO
        exited_fraction = D(self.total_exited) / D(self.total_bought)
        entry_cost = money(self.entry_charges_total * exited_fraction)
        return money(self.realized_pnl_gross - self.exit_charges_total - entry_cost)

    @property
    def unrealized_pnl(self):
        """Mark-to-market P&L on the REMAINING shares. None without a price."""
        avg = self.average_entry_price
        if avg is None or self.current_price is None or self.remaining_quantity == 0:
            return None
        return money(D(self.remaining_quantity) * self._directional_delta(self.current_price, avg))

    @property
    def market_value(self):
        """Current value of remaining shares. None without a price."""
        if self.current_price is None or self.remaining_quantity == 0:
            return None if self.current_price is None else ZERO
        return money(D(self.remaining_quantity) * self.current_price)

    @property
    def return_pct(self) -> Optional[float]:
        """Unrealized return on the remaining cost basis, %. None without price."""
        up = self.unrealized_pnl
        inv = self.invested_amount
        if up is None or inv == ZERO:
            return None
        return round(float(up / inv) * 100, 2)

    # ---- risk -------------------------------------------------------------
    @property
    def risk_per_share(self):
        """Current per-share risk from the mark (or avg entry) to the stop."""
        if self.stop_loss is None:
            return None
        ref = self.current_price if self.current_price is not None else self.average_entry_price
        if ref is None:
            return None
        per = (ref - self.stop_loss) if self.direction == LONG else (self.stop_loss - ref)
        return money(max(ZERO, per))

    @property
    def total_remaining_risk(self):
        """Risk still exposed to the stop across remaining shares. None if no stop."""
        rps = self.risk_per_share
        if rps is None:
            return None
        return money(D(self.remaining_quantity) * rps)

    @property
    def stop_breached(self) -> Optional[bool]:
        if self.stop_loss is None or self.current_price is None:
            return None
        return (self.current_price < self.stop_loss) if self.direction == LONG \
            else (self.current_price > self.stop_loss)

    # ---- duration ---------------------------------------------------------
    def holding_days(self, as_of: Optional[date] = None) -> Optional[int]:
        if self.opened_at is None:
            return None
        end = as_of or (self.last_updated.date() if self.last_updated else None)
        if end is None and self.exits:
            end = max(x.at for x in self.exits).date()
        if end is None:
            return None
        return (end - self.opened_at.date()).days
