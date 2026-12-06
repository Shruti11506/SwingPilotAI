"""Capital accounting, DERIVED from the ledger and open positions (sections 2, 10).

Nothing here stores money; it recomputes the capital picture from the ledger
(the one source of truth for cash) plus the open positions (for invested value
and unrealized P&L). Figures a price is needed for are None, not zero, when the
price is unknown, and the symbols with no price are listed so the UI can say so.
"""

from dataclasses import dataclass, field
from typing import List, Optional

from app.portfolio.ledger import (
    DEPOSIT, WITHDRAWAL, LedgerEntry, running_cash, totals_by_kind,
)
from app.portfolio.money import ZERO, money
from app.portfolio.position import TradePosition


@dataclass
class CapitalAccount:
    net_contributed: object = ZERO        # deposits - withdrawals
    deposits: object = ZERO
    withdrawals: object = ZERO
    available_cash: object = ZERO
    invested_capital: object = ZERO       # cost basis of open shares
    reserved_capital: object = ZERO       # earmarked for PLANNED trades
    realized_pnl: object = ZERO
    unrealized_pnl: Optional[object] = None   # None if any open price unknown
    unrealized_known: object = ZERO           # sum over priced positions
    open_market_value: Optional[object] = None
    total_equity: Optional[object] = None
    total_charges: object = ZERO
    capital_utilization_pct: Optional[float] = None
    prices_missing: List[str] = field(default_factory=list)
    note: str = ""


def capital_account(
    ledger: List[LedgerEntry],
    open_positions: List[TradePosition],
    *,
    reserved: object = ZERO,
    all_positions_for_realized: Optional[List[TradePosition]] = None,
) -> CapitalAccount:
    """Build the capital summary. ``open_positions`` are the live ones (holding
    shares); ``all_positions_for_realized`` (defaults to open) supplies realized
    P&L including already-closed trades when the caller passes the full list."""
    acct = CapitalAccount()
    kinds = totals_by_kind(ledger)
    acct.deposits = kinds[DEPOSIT]
    acct.withdrawals = kinds[WITHDRAWAL]
    acct.net_contributed = money(acct.deposits - acct.withdrawals)
    acct.available_cash = running_cash(ledger)
    acct.reserved_capital = money(reserved)

    invested = ZERO
    unreal_known = ZERO
    mkt_known = ZERO
    any_missing = False
    for p in open_positions:
        invested = money(invested + p.invested_amount)
        up = p.unrealized_pnl
        if up is None:
            any_missing = True
            acct.prices_missing.append(p.symbol)
            mkt_known = money(mkt_known + p.invested_amount)  # fall back to cost
        else:
            unreal_known = money(unreal_known + up)
            mkt_known = money(mkt_known + (p.market_value or ZERO))
    acct.invested_capital = invested
    acct.unrealized_known = unreal_known
    acct.unrealized_pnl = None if any_missing else unreal_known
    acct.open_market_value = mkt_known

    realized_source = all_positions_for_realized if all_positions_for_realized is not None else open_positions
    acct.realized_pnl = sum((p.realized_pnl for p in realized_source), ZERO)
    acct.total_charges = sum((p.total_charges for p in realized_source), ZERO)

    # Equity = cash + market value of open positions (cost-fallback where unpriced).
    acct.total_equity = money(acct.available_cash + mkt_known)
    denom = money(acct.available_cash + invested)
    if denom > ZERO:
        acct.capital_utilization_pct = round(float(invested / denom) * 100, 2)
    if any_missing:
        acct.note = (
            "Unrealized P&L and equity use cost basis for "
            f"{len(acct.prices_missing)} position(s) with no current price; "
            "those symbols are listed in prices_missing."
        )
    return acct
