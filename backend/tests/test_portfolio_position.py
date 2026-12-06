"""Phase 8 sections 4, 5, 6, 7: position math, lifecycle and entry/exit guards."""

from datetime import datetime

import pytest

from app.portfolio.charges import entry_charges, exit_charges
from app.portfolio.errors import DuplicateTransaction, PortfolioError
from app.portfolio.lifecycle import (
    CLOSED, OPEN, PARTIALLY_EXITED, STATES, TARGET_REACHED, can_transition,
    validate_transition,
)
from app.portfolio.money import money
from app.portfolio.operations import apply_entry, record_exit
from app.portfolio.position import EntryFill, ExitFill, TradePosition


def _dt(d=1):
    return datetime(2026, 11, d)


def _pos(**kw):
    return TradePosition(symbol=kw.pop("symbol", "ABC.NS"), **kw)


# --------------------------- lifecycle ------------------------------------ #
def test_a_valid_transition_is_allowed():
    assert can_transition(OPEN, PARTIALLY_EXITED)
    assert validate_transition(OPEN, PARTIALLY_EXITED) == (True, "")


def test_a_closed_trade_is_terminal():
    ok, reason = validate_transition(CLOSED, OPEN)
    assert not ok and "terminal" in reason


def test_an_illegal_transition_is_named():
    ok, reason = validate_transition("PLANNED", CLOSED)
    assert not ok and "not a permitted transition" in reason


def test_all_states_are_known():
    assert len(STATES) == 8


# --------------------------- position math -------------------------------- #
def test_weighted_average_entry_and_pnl():
    p = _pos(entries=[
        EntryFill(10, 250, _dt(1), money("2.96"), "e1"),
        EntryFill(10, 270, _dt(2), money("3.20"), "e2"),
    ], stop_loss=money(245), current_price=money(280))
    assert p.total_bought == 20
    assert p.average_entry_price == money("260.0000")
    assert p.invested_amount == money(5200)
    assert p.unrealized_pnl == money(400)                 # 20*(280-260)
    assert p.market_value == money(5600)
    assert p.return_pct == 7.69
    assert p.risk_per_share == money(35)                  # 280-245
    assert p.total_remaining_risk == money(700)


def test_realized_pnl_is_net_of_charges_on_a_partial_exit():
    p = _pos(entries=[EntryFill(20, 260, _dt(1), money("6.16"), "e1")])
    p.exits.append(ExitFill(10, 295, _dt(5), money(10), reason="target1"))
    assert p.realized_pnl_gross == money(350)             # 10*(295-260)
    # net = 350 - exit 10 - entry 6.16*(10/20)=3.08 -> 336.92
    assert p.realized_pnl == money("336.92")
    assert p.remaining_quantity == 10


def test_unrealized_is_unknown_without_a_price():
    p = _pos(entries=[EntryFill(10, 250, _dt(1), money(0), "e1")])
    assert p.unrealized_pnl is None
    assert p.market_value is None
    assert p.return_pct is None


# --------------------------- operations ----------------------------------- #
def test_apply_entry_opens_and_produces_ledger():
    p = _pos()
    res = apply_entry(p, EntryFill(10, 250, _dt(1), entry_charges(10, 250), "e1"))
    assert p.status == OPEN
    kinds = [l.kind for l in res.ledger_entries]
    assert "TRADE_ENTRY" in kinds and "CHARGE" in kinds


def test_a_second_entry_needs_the_add_path():
    p = _pos(entries=[EntryFill(10, 250, _dt(1), money(0), "e1")])
    with pytest.raises(PortfolioError):
        apply_entry(p, EntryFill(5, 260, _dt(2), money(0), "e2"))        # is_add defaults False
    res = apply_entry(p, EntryFill(5, 260, _dt(2), money(0), "e2"), is_add=True)
    assert p.total_bought == 15 and res.ledger_entries


def test_overselling_is_refused():
    p = _pos(entries=[EntryFill(10, 250, _dt(1), money(0), "e1")])
    with pytest.raises(PortfolioError):
        record_exit(p, quantity=20, fill_price=270, at=_dt(5))


def test_a_duplicate_exit_is_refused():
    p = _pos(entries=[EntryFill(10, 250, _dt(1), money(0), "e1")])
    record_exit(p, quantity=4, fill_price=270, at=_dt(5), idempotency_key="x1")
    with pytest.raises(DuplicateTransaction):
        record_exit(p, quantity=1, fill_price=270, at=_dt(6), idempotency_key="x1",
                    existing_keys={"x1"})


def test_an_invalid_exit_price_is_refused():
    p = _pos(entries=[EntryFill(10, 250, _dt(1), money(0), "e1")])
    with pytest.raises(PortfolioError):
        record_exit(p, quantity=1, fill_price=0, at=_dt(5))


def test_a_full_exit_closes_the_position():
    p = _pos(entries=[EntryFill(10, 250, _dt(1), money(0), "e1")])
    record_exit(p, quantity=4, fill_price=270, at=_dt(5), reason="target1", idempotency_key="x1")
    assert p.status == TARGET_REACHED and p.remaining_quantity == 6
    res = record_exit(p, quantity=6, fill_price=300, at=_dt(7), idempotency_key="x2")
    assert p.status == CLOSED and p.remaining_quantity == 0
    assert res.realized_pnl == money(300)                  # 6*(300-250), no charges here


def test_exiting_a_closed_position_is_refused():
    p = _pos(entries=[EntryFill(10, 250, _dt(1), money(0), "e1")])
    record_exit(p, quantity=10, fill_price=300, at=_dt(5), idempotency_key="x1")
    with pytest.raises(PortfolioError):
        record_exit(p, quantity=1, fill_price=300, at=_dt(6))


def test_exit_reason_sets_the_interim_state():
    p = _pos(entries=[EntryFill(10, 250, _dt(1), money(0), "e1")])
    record_exit(p, quantity=3, fill_price=240, at=_dt(5), reason="stop", idempotency_key="x1")
    assert p.status == "STOP_TRIGGERED"
    record_exit(p, quantity=3, fill_price=270, at=_dt(6), reason="manual", idempotency_key="x2")
    assert p.status == PARTIALLY_EXITED
