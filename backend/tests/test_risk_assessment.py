"""Phase 7 sections 13 and 15: risk-adjusted trade validation and the decision flow.

The central Phase 7 guarantee: risk rules have FINAL authority and can override a
Phase 6 STRONG_CANDIDATE. Risk approval never implies profit.
"""

from datetime import date

from app.risk.assessment import evaluate_trade_risk
from app.risk.inputs import ClosedTrade, EquityPoint, Position, PortfolioState, TradeProposal
from app.risk.profile import RiskProfile


def profile(**kw) -> RiskProfile:
    base = dict(total_capital=100_000)
    base.update(kw)
    return RiskProfile(**base)


def strong(symbol="ABC.NS", entry=250, stop=240, t1=280, t2=300, sector="IT", rr=3.0):
    return TradeProposal(symbol=symbol, entry_price=entry, stop_loss=stop, target1=t1, target2=t2,
                         sector=sector, decision="STRONG_CANDIDATE", opportunity_score=88, risk_reward=rr)


def test_a_clean_strong_candidate_is_approved():
    a = evaluate_trade_risk(strong(), profile(), PortfolioState())
    assert a.verdict in ("APPROVED", "APPROVED_REDUCED_SIZE")
    assert a.approved_quantity > 0
    assert a.phase6_decision == "STRONG_CANDIDATE"
    assert 0 < a.risk_pct_of_capital <= 1.0 + 1e-6


def test_poor_risk_reward_is_rejected_overriding_phase6():
    # Entry 250, stop 240 (risk 10), target 253 -> R:R 0.3, below the 1.5 floor.
    bad = TradeProposal(symbol="ABC.NS", entry_price=250, stop_loss=240, target1=253,
                        sector="IT", decision="STRONG_CANDIDATE", opportunity_score=92, risk_reward=0.3)
    a = evaluate_trade_risk(bad, profile(), PortfolioState())
    assert a.verdict == "REJECTED"
    assert not a.meets_min_risk_reward
    assert a.phase6_decision == "STRONG_CANDIDATE"   # Phase 6 liked it; risk overrode
    assert a.blocking_reasons


def test_a_full_portfolio_risk_budget_blocks_by_limit():
    # Two existing positions already carry ~6% portfolio risk.
    pf = PortfolioState(positions=[
        Position("P1.NS", 300, 100, current_price=100, stop_loss=90, sector="PH"),   # risk 3000
        Position("P2.NS", 300, 100, current_price=100, stop_loss=90, sector="EN"),   # risk 3000
    ])
    a = evaluate_trade_risk(strong(), profile(), pf)
    assert a.verdict == "BLOCKED_BY_RISK_LIMIT"
    assert a.approved_quantity == 0
    assert a.blocking_reasons


def test_a_daily_loss_block_overrides_a_good_setup():
    today = date(2026, 11, 30)
    pf = PortfolioState(closed_trades=[ClosedTrade("X", -3500, today)], as_of=today)  # > 3% of 100k
    a = evaluate_trade_risk(strong(), profile(), pf, today=today)
    assert a.verdict == "BLOCKED_BY_RISK_LIMIT"
    assert a.approved_quantity == 0


def test_a_hard_drawdown_block_overrides_a_good_setup():
    pf = PortfolioState(equity_curve=[
        EquityPoint(date(2026, 11, 1), 100_000), EquityPoint(date(2026, 11, 30), 82_000),  # -18%
    ], initial_capital=100_000)
    a = evaluate_trade_risk(strong(), profile(), pf)
    assert a.verdict == "BLOCKED_BY_RISK_LIMIT"
    assert a.drawdown_action == "trading_blocked"


def test_reduced_drawdown_shrinks_size_not_blocks():
    pf = PortfolioState(equity_curve=[
        EquityPoint(date(2026, 11, 1), 100_000), EquityPoint(date(2026, 11, 30), 88_000),  # -12%
    ], initial_capital=100_000)
    full = evaluate_trade_risk(strong(), profile(), PortfolioState()).approved_quantity
    reduced = evaluate_trade_risk(strong(), profile(), pf)
    assert reduced.drawdown_action == "reduced_risk"
    assert reduced.verdict in ("APPROVED_REDUCED_SIZE", "APPROVED", "WARNING")
    assert 0 < reduced.approved_quantity <= full


def test_reduced_size_when_a_constraint_cuts_the_quantity():
    # Ask for 1000 shares; a tight per-stock exposure cap forces far fewer.
    prop = strong()
    prop.requested_quantity = 1000
    a = evaluate_trade_risk(prop, profile(max_stock_exposure_pct=2.0), PortfolioState())
    assert a.verdict != "REJECTED"
    assert 0 < a.approved_quantity < 1000
    assert a.verdict in ("APPROVED_REDUCED_SIZE", "WARNING", "APPROVED")
    assert a.limiting_constraint is not None


def test_assessment_carries_the_no_profit_notice():
    a = evaluate_trade_risk(strong(), profile(), PortfolioState())
    assert "profit" in a.notice.lower()
    assert a.verdict_meaning


def test_every_decision_lists_its_checks():
    a = evaluate_trade_risk(strong(), profile(), PortfolioState())
    keys = {c.key for c in a.checks}
    # The decision flow surfaces grouped checks covering R:R, sizing, loss
    # limits (levels) and correlation.
    assert {"risk_reward", "sizing", "levels"} <= keys
    assert len(a.checks) >= 4


def test_net_risk_exceeds_gross_because_of_charges():
    a = evaluate_trade_risk(strong(), profile(), PortfolioState())
    assert a.net is not None
    assert a.net.net_risk_at_stop > a.net.gross_risk  # charges + slippage widen the loss
