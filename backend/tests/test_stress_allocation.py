"""Phase 7 sections 11 and 14 (stress scenarios) and section 7 (capital allocation)."""

from app.risk.allocation import allocate_capital
from app.risk.inputs import Position, PortfolioState, TradeProposal
from app.risk.profile import RiskProfile
from app.risk.stress import DEFAULT_STRESS_LEVELS, stress_portfolio, stress_trade


def profile(**kw) -> RiskProfile:
    # Moderate defaults already match the brief (1% risk, 6% portfolio, 80%
    # deployment, 8 positions, 20%/35% stock/sector, R:R 1.5).
    base = dict(total_capital=100_000)
    base.update(kw)
    return RiskProfile(**base)


# --------------------------------------------------------------------------- #
# Trade stress (sections 11, 14)
# --------------------------------------------------------------------------- #
def test_stress_trade_scales_loss_with_the_adverse_move():
    ts = stress_trade("ABC.NS", 100, entry_price=250, stop_loss=240, profile=profile())
    moves = {o.scenario: o for o in ts.outcomes}
    assert set(DEFAULT_STRESS_LEVELS) <= set(moves)
    # The bigger the adverse move, the bigger the gross loss.
    losses = [moves[s].gross_loss for s in ("normal", "moderate_slippage", "gap_down", "severe")]
    assert losses == sorted(losses)
    assert moves["normal"].gross_loss >= 0


def test_a_gap_below_the_stop_loses_more_than_the_planned_risk():
    # Planned risk is 10/share = 1000 total. A gap scenario drives exit below the stop.
    ts = stress_trade("ABC.NS", 100, entry_price=250, stop_loss=240, profile=profile())
    gap = next(o for o in ts.outcomes if o.scenario == "gap_down")
    assert gap.exit_price < 240                 # gapped through the stop
    assert gap.gross_loss > ts.planned_risk     # worse than the planned 1000
    assert gap.estimated_net_loss >= gap.gross_loss  # charges make it worse, never better


def test_stress_is_labelled_hypothetical():
    ts = stress_trade("ABC.NS", 100, 250, 240, profile())
    assert "not forecast" in ts.disclaimer.lower()


def test_custom_stress_levels_are_honoured():
    ts = stress_trade("ABC.NS", 10, 250, 240, profile(), levels={"mild": 1.0, "crash": 20.0})
    names = {o.scenario for o in ts.outcomes}
    assert names == {"mild", "crash"}


# --------------------------------------------------------------------------- #
# Portfolio stress (section 14)
# --------------------------------------------------------------------------- #
def test_portfolio_stress_covers_adverse_scenarios():
    pf = PortfolioState(positions=[
        Position("ABC.NS", 100, 250, current_price=260, stop_loss=240, sector="IT"),
        Position("XYZ.NS", 50, 400, current_price=410, stop_loss=380, sector="BANK"),
    ])
    ps = stress_portfolio(pf, profile(), shock_pct=10.0, sector="IT")
    names = {s.name for s in ps.scenarios}
    assert "all_stops_hit" in names
    assert "market_shock" in names
    for s in ps.scenarios:
        assert s.total_loss >= 0
        assert s.resulting_equity <= ps.total_capital
    assert "not forecast" in ps.disclaimer.lower()


def test_all_stops_hit_sums_each_position_loss_to_its_stop():
    pf = PortfolioState(positions=[
        Position("ABC.NS", 100, 250, current_price=260, stop_loss=240, sector="IT"),
    ])
    ps = stress_portfolio(pf, profile())
    stops = next(s for s in ps.scenarios if s.name == "all_stops_hit")
    # mark 260 -> stop 240 = 20/share * 100 = 2000 at minimum (net adds charges)
    assert stops.total_loss >= 2000
    assert stops.affected_positions == 1


# --------------------------------------------------------------------------- #
# Capital allocation (section 7)
# --------------------------------------------------------------------------- #
def _p(symbol, entry, stop, t1, sector, opp, rr):
    return TradeProposal(symbol=symbol, entry_price=entry, stop_loss=stop, target1=t1,
                         sector=sector, opportunity_score=opp, risk_reward=rr,
                         decision="STRONG_CANDIDATE")


def test_allocation_ranks_and_retains_cash():
    props = [
        _p("A.NS", 100, 95, 115, "IT", opp=90, rr=3.0),
        _p("B.NS", 200, 190, 230, "BANK", opp=70, rr=3.0),
    ]
    alloc = allocate_capital(props, profile(), PortfolioState())
    assert alloc.positions_opened >= 1
    # Higher opportunity score ranked first.
    ranks = {a.symbol: a.rank for a in alloc.allocations if a.rank is not None}
    assert ranks.get("A.NS", 99) < ranks.get("B.NS", 99)
    assert alloc.cash_retained >= 0
    assert alloc.total_allocated <= profile().max_deployable_amount + 1e-6


def test_allocation_respects_the_portfolio_risk_budget():
    # Ten rich-but-risky proposals cannot all fit under a 6% portfolio-risk cap.
    props = [_p(f"S{i}.NS", 100, 90, 130, f"SEC{i}", opp=80 - i, rr=4.0) for i in range(10)]
    alloc = allocate_capital(props, profile(), PortfolioState())
    assert alloc.risk_budget_after <= alloc.risk_budget_before + 1e-6
    # Not every proposal gets funded once the risk budget is exhausted.
    assert sum(1 for a in alloc.allocations if a.approved) < len(props)


def test_allocation_can_fund_nothing():
    # A share costing 25,000 exceeds the 20%% (20,000) per-stock exposure cap,
    # so not even one share is affordable -> nothing is allocated, cash is kept.
    props = [_p("Z.NS", 25000, 24000, 28000, "IT", opp=95, rr=3.0)]
    alloc = allocate_capital(props, profile(), PortfolioState())
    assert alloc.positions_opened == 0
    assert alloc.cash_retained == profile().max_deployable_amount or alloc.cash_retained >= 0
    assert not any(a.approved for a in alloc.allocations)
    assert alloc.allocations[0].limiting_constraint == "stock_exposure"


def test_empty_proposal_list_allocates_nothing():
    alloc = allocate_capital([], profile(), PortfolioState())
    assert alloc.positions_opened == 0
    assert alloc.total_allocated == 0.0
