"""The transaction ledger — the single source of truth for capital (section 3).

Every capital-changing event is an immutable LedgerEntry with a signed cash
delta. Portfolio cash is the running sum of those deltas; nothing else moves
money. Each entry carries an idempotency key so a double-submitted deposit or
exit cannot be recorded twice, and a reference to the position/transaction it
belongs to so the whole account can be reconciled against individual trades.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional

from app.portfolio.money import ZERO, money

# Entry kinds. The sign in CASH_SIGN says how each moves available cash.
DEPOSIT = "DEPOSIT"
WITHDRAWAL = "WITHDRAWAL"
TRADE_ENTRY = "TRADE_ENTRY"            # cash leaves to buy shares
TRADE_EXIT = "TRADE_EXIT"             # proceeds return to cash
CHARGE = "CHARGE"                      # statutory/brokerage cost
ADJUSTMENT = "ADJUSTMENT"             # auditable manual correction

KINDS = (DEPOSIT, WITHDRAWAL, TRADE_ENTRY, TRADE_EXIT, CHARGE, ADJUSTMENT)

#: How each kind moves AVAILABLE CASH. Adjustments carry their own sign.
CASH_SIGN: Dict[str, int] = {
    DEPOSIT: +1,
    WITHDRAWAL: -1,
    TRADE_ENTRY: -1,
    TRADE_EXIT: +1,
    CHARGE: -1,
    ADJUSTMENT: +1,   # amount may itself be negative
}


@dataclass(frozen=True)
class LedgerEntry:
    """One immutable capital event. ``amount`` is always non-negative except
    for an ADJUSTMENT, which may be signed; ``cash_delta`` is the signed effect
    on available cash."""

    kind: str
    amount: object               # Decimal, non-negative (signed only for ADJUSTMENT)
    at: datetime
    idempotency_key: str
    position_id: Optional[int] = None
    symbol: Optional[str] = None
    reason: str = ""
    note: str = ""
    meta: Dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ValueError(f"unknown ledger kind: {self.kind!r}")
        amt = money(self.amount)
        object.__setattr__(self, "amount", amt)
        if self.kind != ADJUSTMENT and amt < ZERO:
            raise ValueError(f"{self.kind} amount must be non-negative, got {amt}")

    @property
    def cash_delta(self):
        """Signed effect on available cash."""
        return money(self.amount * CASH_SIGN[self.kind])


def running_cash(entries: List[LedgerEntry]):
    """Available cash = sum of every signed cash delta. The one way cash moves."""
    total = ZERO
    for e in entries:
        total = money(total + e.cash_delta)
    return total


def dedupe(entries: List[LedgerEntry]) -> List[LedgerEntry]:
    """Drop entries whose idempotency key was already seen (first wins)."""
    seen = set()
    out: List[LedgerEntry] = []
    for e in entries:
        if e.idempotency_key in seen:
            continue
        seen.add(e.idempotency_key)
        out.append(e)
    return out


def has_key(entries: List[LedgerEntry], key: str) -> bool:
    return any(e.idempotency_key == key for e in entries)


def totals_by_kind(entries: List[LedgerEntry]) -> Dict[str, object]:
    """Sum of amounts per kind — used by reconciliation and the capital summary."""
    out: Dict[str, object] = {k: ZERO for k in KINDS}
    for e in entries:
        out[e.kind] = money(out[e.kind] + e.amount)
    return out
