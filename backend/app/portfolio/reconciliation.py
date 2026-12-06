"""Reconciliation and integrity (section 17).

Recomputes the account two independent ways and compares them: cash from the
ledger, versus cash implied by deposits/withdrawals minus net trade cost minus
charges. It also runs structural integrity checks (negative cash, negative
quantity, impossible average, invalid state). Discrepancies are reported, never
silently fixed — a correction must be an auditable ADJUSTMENT ledger entry.
"""

from dataclasses import dataclass, field
from typing import List, Optional

from app.portfolio.ledger import (
    CHARGE, DEPOSIT, TRADE_ENTRY, TRADE_EXIT, WITHDRAWAL, LedgerEntry,
    running_cash, totals_by_kind,
)
from app.portfolio.lifecycle import STATES, TERMINAL
from app.portfolio.money import ZERO, money
from app.portfolio.position import TradePosition

TOLERANCE = money("0.05")   # 5 paise, to absorb rounding across many entries


@dataclass
class Discrepancy:
    code: str
    detail: str
    expected: Optional[float] = None
    actual: Optional[float] = None


@dataclass
class Reconciliation:
    ok: bool = True
    ledger_cash: object = ZERO
    implied_cash: object = ZERO
    cash_difference: object = ZERO
    discrepancies: List[Discrepancy] = field(default_factory=list)
    checks_run: List[str] = field(default_factory=list)


def reconcile(ledger: List[LedgerEntry], positions: List[TradePosition]) -> Reconciliation:
    rec = Reconciliation()
    k = totals_by_kind(ledger)
    rec.ledger_cash = running_cash(ledger)
    rec.implied_cash = money(
        k[DEPOSIT] - k[WITHDRAWAL] - k[TRADE_ENTRY] + k[TRADE_EXIT] - k[CHARGE]
    )
    rec.cash_difference = money(rec.ledger_cash - rec.implied_cash)
    rec.checks_run = [
        "ledger vs implied cash", "non-negative cash", "non-negative quantity",
        "valid average entry", "valid lifecycle state", "exits not exceeding entries",
    ]

    if abs(rec.cash_difference) > TOLERANCE:
        rec.ok = False
        rec.discrepancies.append(Discrepancy(
            "cash_mismatch", "Ledger cash does not match the implied cash from its components.",
            float(rec.implied_cash), float(rec.ledger_cash)))

    if rec.ledger_cash < ZERO:
        rec.ok = False
        rec.discrepancies.append(Discrepancy(
            "negative_cash", "Available cash is negative.", 0.0, float(rec.ledger_cash)))

    for p in positions:
        if p.remaining_quantity < 0:
            rec.ok = False
            rec.discrepancies.append(Discrepancy(
                "negative_quantity", f"{p.symbol} has negative remaining quantity.",
                actual=p.remaining_quantity))
        if p.total_exited > p.total_bought:
            rec.ok = False
            rec.discrepancies.append(Discrepancy(
                "oversold", f"{p.symbol} has more exits than entries.",
                expected=p.total_bought, actual=p.total_exited))
        if p.total_bought > 0 and (p.average_entry_price is None or p.average_entry_price <= ZERO):
            rec.ok = False
            rec.discrepancies.append(Discrepancy(
                "bad_average", f"{p.symbol} has an impossible average entry price."))
        if p.status not in STATES:
            rec.ok = False
            rec.discrepancies.append(Discrepancy(
                "bad_state", f"{p.symbol} is in an unknown state {p.status!r}."))
        if p.status in TERMINAL and p.remaining_quantity > 0:
            rec.ok = False
            rec.discrepancies.append(Discrepancy(
                "terminal_with_shares",
                f"{p.symbol} is {p.status} but still holds {p.remaining_quantity} share(s)."))
    return rec
