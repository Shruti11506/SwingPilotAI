"""Phase 7 sections 5 and 6: portfolio risk, exposure, concentration, correlation."""

import random

from app.risk.correlation import HIGH_CORRELATION, calculate_correlation_risk, pearson
from app.risk.inputs import PortfolioState, Position
from app.risk.portfolio import (
    calculate_portfolio_risk,
    exposure_for,
    remaining_risk_capacity,
)
from app.risk.profile import RiskProfile


def profile(**kw) -> RiskProfile:
    base = dict(
        total_capital=100_000, max_portfolio_risk_pct=6.0,
        max_stock_exposure_pct=20.0, max_sector_exposure_pct=35.0, max_positions_per_sector=3,
    )
    base.update(kw)
    return RiskProfile(**base)


# --------------------------------------------------------------------------- #
# Aggregate risk
# --------------------------------------------------------------------------- #
def test_multiple_positions_aggregate_correctly():
    pf = PortfolioState(positions=[
        Position("A.NS", 10, 1000, stop_loss=950, current_price=1000, sector="it"),
        Position("B.NS", 20, 500, stop_loss=480, current_price=500, sector="bank"),
    ])
    risk = calculate_portfolio_risk(pf, profile())
    assert risk.total_deployed == 20_000  # 10,000 + 10,000
    assert risk.total_planned_risk == 500 + 400  # A 10*50, B 20*20
    assert risk.position_count == 2


def test_risk_at_stop_uses_current_price_not_entry():
    # Price has risen; risk-to-stop is measured from the current mark.
    pf = PortfolioState(positions=[Position("A.NS", 10, 1000, stop_loss=950, current_price=1100)])
    risk = calculate_portfolio_risk(pf, profile())
    assert risk.positions[0].original_risk == 500   # entry->stop
    assert risk.positions[0].current_risk_at_stop == 1500  # mark->stop


def test_remaining_risk_capacity_is_the_budget_minus_used():
    pf = PortfolioState(positions=[Position("A.NS", 10, 1000, stop_loss=940, current_price=1000)])
    p = profile()
    risk = calculate_portfolio_risk(pf, p)
    # Budget 6000, used 600.
    assert risk.remaining_risk_capacity == 6000 - 600
    assert remaining_risk_capacity(pf, p) == risk.remaining_risk_capacity


def test_a_portfolio_over_its_risk_limit_is_flagged_as_a_breach():
    pf = PortfolioState(positions=[Position("A.NS", 100, 1000, stop_loss=900, current_price=1000)])
    risk = calculate_portfolio_risk(pf, profile())  # 100*100 = 10,000 = 10% > 6%
    assert risk.portfolio_risk_pct == 10.0
    assert any("above the" in b for b in risk.breaches)


def test_a_breached_stop_contributes_gap_risk_not_a_comforting_zero():
    # Long whose price has fallen below the stop.
    pf = PortfolioState(positions=[Position("A.NS", 10, 1000, stop_loss=950, current_price=930)])
    risk = calculate_portfolio_risk(pf, profile())
    pr = risk.positions[0]
    assert pr.stop_breached is True
    assert pr.current_risk_at_stop == 0.0  # cannot still exit at the stop
    assert pr.gap_risk == 700  # 10 * (1000 - 930) open loss
    assert risk.total_gap_risk == 700
    assert any("past the stop" in b for b in risk.breaches)


def test_the_brief_distinction_original_vs_current_risk_is_kept():
    pf = PortfolioState(positions=[Position("A.NS", 10, 1000, stop_loss=900, current_price=1050)])
    pr = calculate_portfolio_risk(pf, profile()).positions[0]
    assert pr.original_risk == 1000       # entry 1000 -> stop 900
    assert pr.current_risk_at_stop == 1500  # mark 1050 -> stop 900
    assert pr.original_risk != pr.current_risk_at_stop


# --------------------------------------------------------------------------- #
# Exposure and concentration
# --------------------------------------------------------------------------- #
def test_single_stock_concentration_is_flagged():
    pf = PortfolioState(positions=[Position("A.NS", 30, 1000, stop_loss=950, current_price=1000, sector="it")])
    risk = calculate_portfolio_risk(pf, profile())  # 30,000 = 30% > 20%
    assert any("A.NS" in w and "concentration" in w for w in risk.warnings)


def test_sector_concentration_is_flagged():
    pf = PortfolioState(positions=[
        Position("A.NS", 20, 1000, stop_loss=950, current_price=1000, sector="it"),
        Position("B.NS", 20, 1000, stop_loss=950, current_price=1000, sector="it"),
    ])
    risk = calculate_portfolio_risk(pf, profile())  # 40% in IT > 35%
    assert any("Sector concentration" in w for w in risk.warnings)


def test_too_many_positions_in_a_sector_is_flagged():
    pf = PortfolioState(positions=[
        Position(f"S{i}.NS", 1, 100, stop_loss=95, current_price=100, sector="it") for i in range(4)
    ])
    risk = calculate_portfolio_risk(pf, profile())
    assert any("per-sector limit" in w for w in risk.warnings)


def test_exposure_for_returns_existing_stock_and_sector_capital():
    pf = PortfolioState(positions=[
        Position("A.NS", 10, 1000, stop_loss=950, current_price=1000, sector="it"),
        Position("B.NS", 5, 2000, stop_loss=1900, current_price=2000, sector="it"),
    ])
    exposure = exposure_for(pf, profile(), "A.NS", "it")
    assert exposure["stock"] == 10_000
    assert exposure["sector"] == 20_000


def test_a_position_without_a_current_price_is_excluded_from_unrealized_not_zeroed():
    pf = PortfolioState(positions=[
        Position("A.NS", 10, 1000, stop_loss=950, current_price=None, sector="it"),
    ])
    risk = calculate_portfolio_risk(pf, profile())
    assert risk.total_unrealized == 0.0 or risk.total_unrealized is None
    assert any("no current price" in n for n in risk.notes)


# --------------------------------------------------------------------------- #
# Correlation
# --------------------------------------------------------------------------- #
def test_pearson_is_correct_and_refuses_short_series():
    random.seed(3)
    base = [random.gauss(0, 1) for _ in range(60)]
    same = [x + random.gauss(0, 0.2) for x in base]
    assert pearson(base, same) >= HIGH_CORRELATION
    assert pearson(base[:10], base[:10]) is None  # too few observations


def test_high_correlation_from_returns_is_warned():
    random.seed(4)
    base = [random.gauss(0, 1) for _ in range(60)]
    same = [x + random.gauss(0, 0.1) for x in base]
    pf = PortfolioState(positions=[
        Position("A.NS", 10, 1000, sector="it"),
        Position("B.NS", 10, 1000, sector="bank"),
    ])
    risk = calculate_correlation_risk(pf, profile(), returns={"A.NS": base, "B.NS": same})
    assert any(p.high for p in risk.pairs)
    assert risk.warnings


def test_missing_returns_disclose_the_limitation_rather_than_assuming_independence():
    pf = PortfolioState(positions=[
        Position("A.NS", 10, 1000, sector="it"),
        Position("B.NS", 10, 1000, sector="it"),
    ])
    risk = calculate_correlation_risk(pf, profile())
    assert risk.data_available is False
    assert any("could not be computed" in l for l in risk.limitations)


def test_a_sector_proxy_group_over_its_limit_is_warned_even_without_returns():
    pf = PortfolioState(positions=[
        Position("A.NS", 25, 1000, sector="it"),
        Position("B.NS", 25, 1000, sector="it"),
    ])
    risk = calculate_correlation_risk(pf, profile(max_correlated_group_exposure_pct=40.0))
    assert any(g.over_limit for g in risk.groups)
    assert any("correlated-group" in w.lower() for w in risk.warnings)


def test_fewer_than_two_positions_has_no_correlation_to_assess():
    pf = PortfolioState(positions=[Position("A.NS", 10, 1000, sector="it")])
    risk = calculate_correlation_risk(pf, profile())
    assert any("Fewer than two positions" in l for l in risk.limitations)
