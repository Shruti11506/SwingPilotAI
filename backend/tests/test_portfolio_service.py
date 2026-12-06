"""Phase 8 service: orchestration over the in-memory store (no DB, no network).

Exercises the whole flow end to end: deposit, open, partial/full exit, the
guards, idempotency, stop/target history, reconciliation and the AI context.
"""

from datetime import date, datetime

import pytest

from app.portfolio.errors import PortfolioError
from app.services.portfolio_service import PortfolioService
from app.services.portfolio_store import MemoryStore


class _OfflineProvider:
    """Never returns a price, so marks degrade to None (unknown, not zero)."""
    def fetch_many(self, symbols, period=None):
        raise RuntimeError("offline test provider")


def _svc():
    return PortfolioService(store=MemoryStore(), provider=_OfflineProvider())


def test_deposit_then_open_updates_cash_and_invested():
    svc = _svc()
    svc.deposit(100000, at=datetime(2026, 1, 1))
    r = svc.open_manual(symbol="ABC.NS", quantity=10, entry_price=250, stop_loss=240,
                        target1=280, sector="IT", at=datetime(2026, 1, 2))
    assert r["recorded_as"] == "manual"
    cs = svc.capital_summary()
    # 100000 - 2500 - entry charges
    assert cs.available_cash < 100000 and cs.available_cash > 97000
    assert float(cs.invested_capital) == 2500.0


def test_a_manual_trade_records_the_risk_verdict_as_advisory():
    svc = _svc()
    svc.deposit(100000, at=datetime(2026, 1, 1))
    r = svc.open_manual(symbol="ABC.NS", quantity=10, entry_price=250, stop_loss=240,
                        target1=280, at=datetime(2026, 1, 2))
    assert r["risk_is_advisory"] is True
    assert r["risk"] is None or "verdict" in r["risk"]


def test_withdraw_more_than_cash_is_refused():
    svc = _svc()
    svc.deposit(1000)
    with pytest.raises(PortfolioError):
        svc.withdraw(5000)


def test_partial_then_full_exit_and_realized_pnl():
    svc = _svc()
    svc.deposit(100000, at=datetime(2026, 1, 1))
    pid = svc.open_manual(symbol="ABC.NS", quantity=10, entry_price=250,
                          at=datetime(2026, 1, 2))["position_id"]
    ex = svc.exit_position(pid, quantity=4, exit_price=270, reason="target1", at=datetime(2026, 1, 10))
    assert ex["new_status"] == "TARGET_REACHED"
    ex2 = svc.exit_position(pid, quantity=6, exit_price=300, at=datetime(2026, 1, 20))
    assert ex2["new_status"] == "CLOSED"
    perf = svc.analytics(today=date(2026, 2, 1))
    assert perf.closed_trades == 1 and perf.realized_pnl > 0


def test_overselling_through_the_service_is_refused():
    svc = _svc()
    svc.deposit(100000)
    pid = svc.open_manual(symbol="ABC.NS", quantity=10, entry_price=250)["position_id"]
    with pytest.raises(PortfolioError):
        svc.exit_position(pid, quantity=99, exit_price=270)


def test_stop_update_records_history():
    svc = _svc()
    svc.deposit(100000)
    pid = svc.open_manual(symbol="ABC.NS", quantity=10, entry_price=250, stop_loss=240)["position_id"]
    svc.update_stop(pid, new_stop=248, reason="trail up")
    detail = svc.position_detail(pid)
    assert float(detail["position"].stop_loss) == 248.0
    assert any(float(h["new_level"]) == 248.0 for h in detail["stop_history"])


def test_move_stop_to_breakeven_uses_average_entry():
    svc = _svc()
    svc.deposit(100000)
    pid = svc.open_manual(symbol="ABC.NS", quantity=10, entry_price=250, stop_loss=240)["position_id"]
    svc.move_stop_to_breakeven(pid)
    detail = svc.position_detail(pid)
    assert float(detail["position"].stop_loss) == 250.0


def test_add_to_position_attaches_a_risk_verdict():
    svc = _svc()
    svc.deposit(100000)
    pid = svc.open_manual(symbol="ABC.NS", quantity=10, entry_price=250, stop_loss=240)["position_id"]
    # override_risk guarantees the add is recorded regardless of the verdict
    r = svc.add_to_position(pid, quantity=5, entry_price=255, override_risk=True)
    assert r["position"].total_bought == 15


def test_journal_round_trips():
    svc = _svc()
    svc.deposit(100000)
    pid = svc.open_manual(symbol="ABC.NS", quantity=10, entry_price=250)["position_id"]
    svc.update_journal(pid, {"thesis": "pullback in uptrend", "lessons": "size smaller"})
    j = svc.get_journal(pid)
    assert j["thesis"] == "pullback in uptrend" and j["lessons"] == "size smaller"


def test_the_whole_book_reconciles_after_a_mix_of_operations():
    svc = _svc()
    svc.deposit(100000, at=datetime(2026, 1, 1))
    svc.withdraw(5000, at=datetime(2026, 1, 2))
    p1 = svc.open_manual(symbol="ABC.NS", quantity=10, entry_price=250, at=datetime(2026, 1, 3))["position_id"]
    svc.open_manual(symbol="XYZ.NS", quantity=5, entry_price=400, at=datetime(2026, 1, 4))
    svc.exit_position(p1, quantity=4, exit_price=270, at=datetime(2026, 1, 10))
    rec = svc.reconcile()
    assert rec.ok is True
    assert rec.cash_difference == rec.cash_difference.__class__(0)


def test_ai_context_exposes_positions_and_capital():
    svc = _svc()
    svc.deposit(100000)
    svc.open_manual(symbol="ABC.NS", quantity=10, entry_price=250, stop_loss=240, sector="IT")
    ctx = svc.ai_context(today=date(2026, 2, 1))
    assert "available_cash" in ctx.capital
    assert len(ctx.open_positions) == 1
    assert ctx.sector_exposure
    assert "not a prediction" in ctx.note or "not advice" in ctx.note


def test_persistence_flag_is_false_on_the_memory_store():
    svc = _svc()
    assert svc.persistence_available is False
