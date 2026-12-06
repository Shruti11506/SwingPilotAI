"""Phase 7 sections 3 and 4: risk-per-trade and position sizing.

The brief's worked example is the first test. The rest pin the constraint
arithmetic: the final size is the lowest ceiling, every edge case (zero,
invalid stop, entry equals stop, negative, missing data) is handled, and a
zero size is a rejection with the binding constraint named.
"""

from app.risk.inputs import EventInfo, LiquidityInfo, PortfolioState, Position, TradeProposal
from app.risk.profile import RiskProfile
from app.risk.sizing import (
    CONSTRAINTS,
    calculate_position_size,
    calculate_risk_per_trade,
)


def unconstrained_profile(**kw) -> RiskProfile:
    base = dict(
        total_capital=100_000, max_risk_per_trade_pct=1.0, max_capital_deployment_pct=100.0,
        max_stock_exposure_pct=100.0, max_sector_exposure_pct=100.0, max_portfolio_risk_pct=100.0,
    )
    base.update(kw)
    return RiskProfile(**base)


def liquid_proposal(**kw) -> TradeProposal:
    base = dict(
        symbol="TCS.NS", entry_price=250.0, stop_loss=240.0, target1=270.0, target2=280.0,
        sector="it", liquidity=LiquidityInfo(avg_traded_value_20d=600_000_000),
    )
    base.update(kw)
    return TradeProposal(**base)


# --------------------------------------------------------------------------- #
# Risk per trade (section 3) - the brief's worked example
# --------------------------------------------------------------------------- #
def test_the_briefs_risk_per_trade_example():
    # Capital 10,000, 1% risk, entry 250, stop 240.
    profile = RiskProfile(total_capital=10_000, max_risk_per_trade_pct=1.0)
    result = calculate_risk_per_trade(liquid_proposal(), profile)
    assert result.max_risk_amount == 100.0
    assert result.risk_per_share == 10.0
    assert result.quantity == 10
    assert result.capital_required == 2500.0
    assert result.planned_loss == 100.0


def test_risk_per_trade_rejects_a_stop_on_the_wrong_side():
    profile = RiskProfile(total_capital=10_000)
    result = calculate_risk_per_trade(
        TradeProposal("X.NS", 250.0, 260.0), profile  # stop above entry for a long
    )
    assert not result.valid
    assert any("wrong side" in e for e in result.errors)


# --------------------------------------------------------------------------- #
# Constraint ceilings (section 4)
# --------------------------------------------------------------------------- #
def test_the_seven_constraints_are_all_evaluated():
    sizing = calculate_position_size(liquid_proposal(), unconstrained_profile())
    assert {c.key for c in sizing.ceilings} == set(CONSTRAINTS)


def test_risk_binds_when_it_is_the_smallest_ceiling():
    sizing = calculate_position_size(liquid_proposal(), unconstrained_profile())
    assert sizing.limiting_constraint == "risk"
    assert sizing.final_quantity == 100  # 1000 budget / 10 risk


def test_capital_binds_when_deployment_is_small():
    profile = unconstrained_profile(max_risk_per_trade_pct=10.0, max_capital_deployment_pct=20.0)
    sizing = calculate_position_size(liquid_proposal(), profile)
    assert sizing.limiting_constraint == "capital"
    assert sizing.final_quantity == 80  # 20,000 / 250


def test_portfolio_risk_binds_when_little_budget_remains():
    profile = unconstrained_profile(max_risk_per_trade_pct=10.0)
    sizing = calculate_position_size(
        liquid_proposal(), profile, remaining_portfolio_risk=50.0,
    )
    assert sizing.limiting_constraint == "portfolio_risk"
    assert sizing.final_quantity == 5  # 50 / 10


def test_stock_exposure_binds_when_concentration_is_tight():
    profile = unconstrained_profile(max_risk_per_trade_pct=10.0, max_stock_exposure_pct=5.0)
    sizing = calculate_position_size(liquid_proposal(), profile)
    assert sizing.limiting_constraint == "stock_exposure"
    assert sizing.final_quantity == 20  # 5000 / 250


def test_liquidity_binds_for_a_thin_stock():
    profile = unconstrained_profile(max_risk_per_trade_pct=50.0, max_position_vs_adv_pct=10.0)
    proposal = liquid_proposal(liquidity=LiquidityInfo(avg_traded_value_20d=100_000))
    sizing = calculate_position_size(proposal, profile)
    assert sizing.limiting_constraint == "liquidity"
    assert sizing.final_quantity == 40  # 10% of 100,000 = 10,000 / 250


def test_event_risk_rejects_when_policy_rejects():
    profile = unconstrained_profile()
    proposal = liquid_proposal(event=EventInfo(days_to_event=1, title="Results"))
    sizing = calculate_position_size(proposal, profile)
    assert sizing.final_quantity == 0
    assert sizing.limiting_constraint == "event_risk"
    assert not sizing.approved
    assert "zero" in sizing.rejection_reason.lower() or "event" in sizing.rejection_reason.lower()


def test_event_risk_scales_when_policy_scales():
    profile = unconstrained_profile(event_risk_size_factor=0.5)
    proposal = liquid_proposal(event=EventInfo(days_to_event=1, title="Results"))
    sizing = calculate_position_size(proposal, profile)
    # Risk ceiling is 100 shares; event scales to 50.
    assert sizing.event_quantity == 50


def test_liquidity_is_not_applied_when_data_is_missing():
    profile = unconstrained_profile(max_risk_per_trade_pct=50.0)
    proposal = liquid_proposal(liquidity=LiquidityInfo(avg_traded_value_20d=None))
    sizing = calculate_position_size(proposal, profile)
    liq = next(c for c in sizing.ceilings if c.key == "liquidity")
    assert liq.applied is False
    assert sizing.liquidity_quantity is None


def test_a_requested_quantity_caps_the_size_but_never_raises_it():
    sizing = calculate_position_size(
        liquid_proposal(requested_quantity=5), unconstrained_profile()
    )
    assert sizing.final_quantity == 5
    assert sizing.limiting_constraint == "requested"


# --------------------------------------------------------------------------- #
# Edge cases (section 19)
# --------------------------------------------------------------------------- #
def test_entry_equal_to_stop_is_rejected():
    sizing = calculate_position_size(
        TradeProposal("X.NS", 250.0, 250.0), unconstrained_profile()
    )
    assert sizing.final_quantity == 0
    assert "not usable" in sizing.rejection_reason or "undefined" in sizing.rejection_reason


def test_an_invalid_stop_for_the_side_is_rejected():
    sizing = calculate_position_size(
        TradeProposal("X.NS", 250.0, 260.0), unconstrained_profile()  # long stop above entry
    )
    assert sizing.final_quantity == 0
    assert not sizing.approved


def test_a_negative_price_is_rejected():
    sizing = calculate_position_size(
        TradeProposal("X.NS", -250.0, -260.0), unconstrained_profile()
    )
    assert sizing.final_quantity == 0


def test_a_zero_risk_budget_yields_zero_shares_with_a_reason():
    profile = unconstrained_profile(max_risk_per_trade_pct=0.0001)
    sizing = calculate_position_size(liquid_proposal(entry_price=100000.0, stop_loss=99000.0), profile)
    assert sizing.final_quantity == 0
    assert sizing.rejection_reason
    assert sizing.limiting_constraint is not None


def test_whole_shares_only():
    sizing = calculate_position_size(
        liquid_proposal(entry_price=333.0, stop_loss=330.0), unconstrained_profile()
    )
    assert isinstance(sizing.final_quantity, int)


def test_an_approved_size_reports_capital_risk_and_effective_risk():
    sizing = calculate_position_size(liquid_proposal(), unconstrained_profile())
    assert sizing.approved
    assert sizing.capital_required > 0
    assert sizing.planned_risk > 0
    assert sizing.effective_risk >= sizing.planned_risk  # net >= gross after costs
    assert sizing.net is not None


def test_the_final_quantity_is_the_minimum_of_the_applied_ceilings():
    profile = unconstrained_profile(
        max_risk_per_trade_pct=50.0, max_capital_deployment_pct=10.0, max_stock_exposure_pct=100.0
    )
    sizing = calculate_position_size(liquid_proposal(), profile)
    applied = [c.max_quantity for c in sizing.ceilings if c.applied and c.max_quantity is not None]
    assert sizing.final_quantity == min(applied)
