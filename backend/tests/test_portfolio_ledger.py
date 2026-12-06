"""Phase 8 sections 2, 3, 10: money, the ledger and capital accounting."""

from datetime import datetime

from app.portfolio.accounting import capital_account
from app.portfolio.ledger import (
    CHARGE, DEPOSIT, TRADE_ENTRY, TRADE_EXIT, WITHDRAWAL, LedgerEntry,
    dedupe, running_cash, totals_by_kind,
)
from app.portfolio.money import D, money, price
from app.portfolio.position import EntryFill, TradePosition


def _dt(d=1):
    return datetime(2026, 11, d)


# --------------------------- money ---------------------------------------- #
def test_money_is_decimal_and_half_up():
    assert money(0.1) + money(0.2) == money(0.3)        # no binary-float drift
    assert money("2500.005") == money("2500.01")         # round half up
    assert price(177.30501) == price("177.3050")


def test_money_rejects_non_numeric():
    import pytest
    with pytest.raises(ValueError):
        D("not a number")


# --------------------------- ledger --------------------------------------- #
def test_cash_is_the_signed_sum_of_deltas():
    entries = [
        LedgerEntry(DEPOSIT, 100000, _dt(1), "d1"),
        LedgerEntry(TRADE_ENTRY, 25000, _dt(2), "e1", symbol="X"),
        LedgerEntry(CHARGE, 3, _dt(2), "c1"),
        LedgerEntry(TRADE_EXIT, 26000, _dt(3), "x1", symbol="X"),
        LedgerEntry(WITHDRAWAL, 1000, _dt(4), "w1"),
    ]
    # 100000 - 25000 - 3 + 26000 - 1000
    assert running_cash(entries) == money(99997)


def test_a_deposit_raises_cash_a_withdrawal_lowers_it():
    assert LedgerEntry(DEPOSIT, 500, _dt(), "a").cash_delta == money(500)
    assert LedgerEntry(WITHDRAWAL, 500, _dt(), "b").cash_delta == money(-500)
    assert LedgerEntry(TRADE_ENTRY, 500, _dt(), "c").cash_delta == money(-500)
    assert LedgerEntry(TRADE_EXIT, 500, _dt(), "d").cash_delta == money(500)


def test_duplicate_idempotency_keys_are_dropped():
    entries = [
        LedgerEntry(DEPOSIT, 100000, _dt(1), "dep1"),
        LedgerEntry(DEPOSIT, 100000, _dt(1), "dep1"),   # duplicate
    ]
    assert running_cash(dedupe(entries)) == money(100000)


def test_an_unknown_kind_is_rejected():
    import pytest
    with pytest.raises(ValueError):
        LedgerEntry("TELEPORT", 1, _dt(), "k")


def test_a_negative_non_adjustment_amount_is_rejected():
    import pytest
    with pytest.raises(ValueError):
        LedgerEntry(DEPOSIT, -5, _dt(), "k")


def test_an_adjustment_may_be_signed():
    assert LedgerEntry("ADJUSTMENT", -250, _dt(), "adj").cash_delta == money(-250)


def test_totals_by_kind_sums_each_bucket():
    entries = [
        LedgerEntry(DEPOSIT, 100000, _dt(1), "d1"),
        LedgerEntry(DEPOSIT, 50000, _dt(2), "d2"),
        LedgerEntry(CHARGE, 10, _dt(3), "c1"),
    ]
    totals = totals_by_kind(entries)
    assert totals[DEPOSIT] == money(150000)
    assert totals[CHARGE] == money(10)


# --------------------------- accounting ----------------------------------- #
def _pos(symbol, qty, entry, charge, mark=None):
    return TradePosition(
        symbol=symbol,
        entries=[EntryFill(qty, entry, _dt(2), money(charge), f"{symbol}e")],
        current_price=money(mark) if mark is not None else None,
    )


def test_capital_account_is_derived_from_ledger_and_positions():
    ledger = [
        LedgerEntry(DEPOSIT, 100000, _dt(1), "d1"),
        LedgerEntry(TRADE_ENTRY, 2500, _dt(2), "e1", symbol="ABC"),
        LedgerEntry(CHARGE, 2.96, _dt(2), "c1"),
    ]
    pos = _pos("ABC.NS", 10, 250, "2.96", mark=280)
    acct = capital_account(ledger, [pos])
    assert acct.available_cash == money("97497.04")       # 100000-2500-2.96
    assert acct.invested_capital == money(2500)
    assert acct.unrealized_pnl == money(300)              # 10*(280-250)
    assert acct.total_equity == money("100297.04")        # cash + 2800 mkt value
    assert acct.capital_utilization_pct == 2.5


def test_a_position_without_a_price_makes_unrealized_unknown_not_zero():
    ledger = [LedgerEntry(DEPOSIT, 100000, _dt(1), "d1"),
              LedgerEntry(TRADE_ENTRY, 2500, _dt(2), "e1")]
    pos = _pos("ABC.NS", 10, 250, "0", mark=None)
    acct = capital_account(ledger, [pos])
    assert acct.unrealized_pnl is None                    # unknown, not 0
    assert "ABC.NS" in acct.prices_missing
    # equity falls back to cost basis for the unpriced position
    assert acct.total_equity == money("100000.00")


def test_equity_equals_cash_when_no_positions_are_open():
    ledger = [LedgerEntry(DEPOSIT, 100000, _dt(1), "d1")]
    acct = capital_account(ledger, [])
    assert acct.total_equity == acct.available_cash == money(100000)
