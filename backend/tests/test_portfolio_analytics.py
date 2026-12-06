"""Phase 8 sections 11 and 17: performance analytics and reconciliation."""

from datetime import date, datetime

from app.portfolio.analytics import performance
from app.portfolio.charges import entry_charges, exit_charges
from app.portfolio.ledger import DEPOSIT, LedgerEntry
from app.portfolio.money import money
from app.portfolio.operations import apply_entry, record_exit
from app.portfolio.position import EntryFill, TradePosition
from app.portfolio.reconciliation import reconcile


def _closed_trade(symbol, qty, buy, sell, dopen, dclose, ledger):
    p = TradePosition(symbol=symbol, opened_at=datetime(*dopen))
    r = apply_entry(p, EntryFill(qty, buy, datetime(*dopen), entry_charges(qty, buy), f"{symbol}e"))
    ledger.extend(r.ledger_entries)
    r2 = record_exit(p, quantity=qty, fill_price=sell, at=datetime(*dclose),
                     charges=exit_charges(qty, sell), reason="manual", idempotency_key=f"{symbol}x")
    ledger.extend(r2.ledger_entries)
    return p


def _book():
    ledger = [LedgerEntry(DEPOSIT, 100000, datetime(2026, 1, 1), "d1")]
    trades = [
        _closed_trade("A", 10, 250, 300, (2026, 1, 2), (2026, 1, 20), ledger),   # win
        _closed_trade("B", 20, 100, 90, (2026, 2, 1), (2026, 2, 10), ledger),    # loss
        _closed_trade("C", 5, 500, 560, (2026, 3, 1), (2026, 3, 15), ledger),    # win
    ]
    return ledger, trades


# --------------------------- analytics ------------------------------------ #
def test_performance_uses_closed_trades_only():
    _, trades = _book()
    # add an OPEN position that must be ignored
    open_pos = TradePosition(symbol="D", entries=[EntryFill(1, 100, datetime(2026, 4, 1), money(0), "de")])
    perf = performance(trades + [open_pos], as_of=date(2026, 4, 1))
    assert perf.closed_trades == 3                         # open one excluded
    assert perf.winning_trades == 2 and perf.losing_trades == 1
    assert perf.win_rate_pct == 66.67
    assert perf.profit_factor is not None and perf.profit_factor > 1
    assert perf.best_trade > 0 and perf.worst_trade < 0


def test_empty_history_is_a_defined_empty_state():
    perf = performance([])
    assert perf.has_history is False
    assert perf.closed_trades == 0
    assert perf.win_rate_pct is None
    assert "No closed trades" in perf.note


def test_few_trades_are_flagged_low_confidence():
    _, trades = _book()
    perf = performance(trades)
    assert perf.low_confidence is True                     # 3 < 10
    assert "not yet statistically meaningful" in perf.note


def test_profit_factor_is_none_without_a_loss():
    ledger = []
    trades = [
        _closed_trade("A", 10, 250, 300, (2026, 1, 2), (2026, 1, 20), ledger),
        _closed_trade("C", 5, 500, 560, (2026, 3, 1), (2026, 3, 15), ledger),
    ]
    perf = performance(trades)
    assert perf.losing_trades == 0
    assert perf.profit_factor is None                      # no losses -> undefined, not inf


def test_monthly_buckets_realized_by_close_month():
    _, trades = _book()
    perf = performance(trades)
    months = {m["month"] for m in perf.monthly}
    assert {"2026-01", "2026-02", "2026-03"} <= months


# --------------------------- reconciliation ------------------------------- #
def test_a_balanced_book_reconciles():
    ledger, trades = _book()
    rec = reconcile(ledger, trades)
    assert rec.ok is True
    assert rec.cash_difference == money(0)
    assert not rec.discrepancies


def test_reconciliation_flags_a_tampered_ledger():
    ledger, trades = _book()
    # inject an orphan exit with no matching position cost -> cash no longer matches components?
    # Instead, drop a charge to desync ledger vs implied: remove one entry.
    bad = [e for e in ledger if e.kind != "CHARGE"] + [LedgerEntry("ADJUSTMENT", -99999, datetime(2026, 5, 1), "bad")]
    # ADJUSTMENT is counted in ledger cash but not in the implied-from-components sum
    rec = reconcile(bad, trades)
    assert rec.ok is False
    assert any(d.code == "cash_mismatch" for d in rec.discrepancies)


def test_reconciliation_detects_overselling():
    from app.portfolio.position import ExitFill
    p = TradePosition(symbol="X", entries=[EntryFill(5, 100, datetime(2026, 1, 1), money(0), "e")])
    p.exits = [ExitFill(10, 110, datetime(2026, 1, 2), money(0), idempotency_key="x")]  # oversold
    rec = reconcile([], [p])
    assert rec.ok is False
    assert any(d.code in ("oversold", "negative_quantity") for d in rec.discrepancies)
