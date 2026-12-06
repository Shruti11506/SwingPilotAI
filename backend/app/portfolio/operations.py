"""Entry and exit operations with every guard the brief requires (sections 6, 7).

These are pure functions over a TradePosition. They mutate the position's fills
and status and RETURN the ledger entries the change produces, so the service can
persist the position and the ledger atomically. All the invariants live here:
no overselling, no negative quantity, no duplicate transaction, no invalid
price, no exit on a closed position, and no silent add-to-position.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional

from app.portfolio.errors import DuplicateTransaction, PortfolioError
from app.portfolio.ledger import CHARGE, TRADE_ENTRY, TRADE_EXIT, LedgerEntry
from app.portfolio.lifecycle import (
    CLOSED, OPEN, PARTIALLY_EXITED, STOP_TRIGGERED, TARGET_REACHED, TERMINAL,
    TransitionRecord,
)
from app.portfolio.money import ZERO, money
from app.portfolio.position import EntryFill, ExitFill, TradePosition


@dataclass
class OpResult:
    """The outcome of an operation: ledger entries, transition, realized P&L."""
    ledger_entries: List[LedgerEntry]
    transition: Optional[TransitionRecord] = None
    realized_pnl: object = ZERO     # Decimal, for this operation only


def _exit_state(reason: str, remaining: int) -> str:
    if remaining == 0:
        return CLOSED
    r = (reason or "").lower()
    if "target" in r:
        return TARGET_REACHED
    if "stop" in r:
        return STOP_TRIGGERED
    return PARTIALLY_EXITED


def apply_entry(
    position: TradePosition,
    fill: EntryFill,
    *,
    existing_keys: Optional[set] = None,
    is_add: bool = False,
) -> OpResult:
    """Record a buy fill. ``is_add`` must be True to add to an existing position
    (the service gates that on the risk engine). Never averages down silently."""
    keys = existing_keys or set()
    if fill.idempotency_key and fill.idempotency_key in keys:
        raise DuplicateTransaction(f"entry {fill.idempotency_key} already recorded")
    if fill.price <= ZERO:
        raise PortfolioError("entry price must be positive")
    if position.status in TERMINAL:
        raise PortfolioError(f"cannot add to a {position.status} position")
    if position.entries and not is_add:
        raise PortfolioError(
            "this position already has an entry; adding to it must go through the "
            "risk-checked add-to-position path"
        )

    previous = position.status
    position.entries.append(fill)
    if position.opened_at is None:
        position.opened_at = fill.at
    position.last_updated = fill.at
    if previous != OPEN and not position.exits:
        position.status = OPEN

    ledger = [
        LedgerEntry(TRADE_ENTRY, fill.value, fill.at,
                    idempotency_key=(fill.idempotency_key or f"entry:{position.symbol}:{fill.at.isoformat()}"),
                    position_id=position.position_id, symbol=position.symbol,
                    reason="add to position" if is_add else "open position"),
    ]
    if fill.charges > ZERO:
        ledger.append(LedgerEntry(CHARGE, fill.charges, fill.at,
                      idempotency_key=f"charge:entry:{fill.idempotency_key or fill.at.isoformat()}",
                      position_id=position.position_id, symbol=position.symbol,
                      reason="entry charges"))
    transition = (TransitionRecord(previous, position.status, fill.at, "entry recorded")
                  if previous != position.status else None)
    return OpResult(ledger_entries=ledger, transition=transition)


def record_exit(
    position: TradePosition,
    *,
    quantity: int,
    fill_price,
    at: datetime,
    charges=ZERO,
    reason: str = "manual",
    idempotency_key: str = "",
    note: str = "",
    existing_keys: Optional[set] = None,
) -> OpResult:
    """Record a partial or full exit with every guard applied."""
    keys = existing_keys or set()
    price_d = money(fill_price)

    if idempotency_key and idempotency_key in keys:
        raise DuplicateTransaction(f"exit {idempotency_key} already recorded")
    if position.status in TERMINAL:
        raise PortfolioError(f"cannot exit a {position.status} position")
    if position.remaining_quantity <= 0:
        raise PortfolioError("position holds no shares to exit")
    if quantity <= 0:
        raise PortfolioError("exit quantity must be positive")
    if quantity > position.remaining_quantity:
        raise PortfolioError(
            f"cannot exit {quantity}; only {position.remaining_quantity} share(s) are held"
        )
    if price_d <= ZERO:
        raise PortfolioError("exit price must be positive")

    avg_before = position.average_entry_price
    previous = position.status

    exit_fill = ExitFill(quantity=quantity, price=price_d, at=at, charges=money(charges),
                         reason=reason, idempotency_key=idempotency_key, note=note)
    position.exits.append(exit_fill)
    position.last_updated = at
    position.status = _exit_state(reason, position.remaining_quantity)

    # Realized P&L for THIS exit (weighted-average cost), net of its own charges.
    delta = (price_d - avg_before) if position.direction == "long" else (avg_before - price_d)
    realized_this = money(money(quantity * delta) - money(charges))

    ledger = [
        LedgerEntry(TRADE_EXIT, exit_fill.value, at,
                    idempotency_key=(idempotency_key or f"exit:{position.symbol}:{at.isoformat()}"),
                    position_id=position.position_id, symbol=position.symbol,
                    reason=f"exit ({reason})"),
    ]
    if money(charges) > ZERO:
        ledger.append(LedgerEntry(CHARGE, money(charges), at,
                      idempotency_key=f"charge:exit:{idempotency_key or at.isoformat()}",
                      position_id=position.position_id, symbol=position.symbol,
                      reason="exit charges"))
    transition = TransitionRecord(previous, position.status, at, f"exit: {reason}",
                                  related_transaction=idempotency_key or None,
                                  price=float(price_d))
    return OpResult(ledger_entries=ledger, transition=transition, realized_pnl=realized_this)
