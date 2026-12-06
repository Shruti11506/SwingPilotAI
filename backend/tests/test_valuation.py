"""Phase 5 step 3: valuation analysis.

The engine must hold four lines that are easy to cross: a loss-making company
has no P/E, a low multiple is not a recommendation, a peer median of two names
is not a sector, and a handful of year-end snapshots is not a valuation band.
"""

from datetime import date, timedelta

from app.fundamentals.metrics import growth_metrics
from app.fundamentals.valuation import MIN_PEERS, assess_valuation
from tests.fixtures import financials as F


def multiples(assessment):
    return {m.key: m for m in assessment.multiples}


def assess(**kwargs):
    statements = kwargs.pop("statements", F.growing_company())
    inputs = kwargs.pop("inputs", F.valuation_inputs())
    return assess_valuation("TESTCO", inputs, statements, **kwargs)


# --------------------------------------------------------------------------- #
# Multiples
# --------------------------------------------------------------------------- #
def test_reported_multiples_are_surfaced_with_a_band_and_a_basis():
    found = multiples(assess())
    assert found["pe"].value == 25.0
    assert found["pe"].band == "elevated"
    assert found["pe"].basis
    assert found["pb"].value == 4.0
    assert found["ev_ebitda"].value == 14.0


def test_negative_earnings_make_the_pe_meaningless_rather_than_large():
    found = multiples(
        assess(inputs=F.valuation_inputs(trailing_eps=-5.0, trailing_pe=None))
    )
    assert found["pe"].value is None
    assert "loss-making" in found["pe"].reason.lower()
    assert found["pe"].inputs["trailing_eps"] == -5.0


def test_negative_earnings_still_leave_book_value_usable():
    assessment = assess(inputs=F.valuation_inputs(trailing_eps=-5.0, trailing_pe=None))
    assert multiples(assessment)["pb"].value == 4.0
    assert any("book value" in note.lower() for note in assessment.observations)


def test_peg_needs_both_a_usable_pe_and_a_measured_growth_rate():
    statements = F.growing_company()
    with_growth = assess(
        statements=statements,
        earnings_growth=growth_metrics(statements)["net_income_growth"],
    )
    assert multiples(with_growth)["peg"].value is not None

    without_growth = assess(statements=statements)
    assert multiples(without_growth)["peg"].value is None
    assert "growth" in multiples(without_growth)["peg"].reason


def test_a_high_multiple_is_recorded_as_a_risk():
    assessment = assess(inputs=F.valuation_inputs(trailing_pe=80.0, trailing_eps=8.0))
    assert assessment.risks
    assert any("further to fall" in risk for risk in assessment.risks)


def test_a_low_multiple_is_not_treated_as_a_buy_signal():
    assessment = assess(inputs=F.valuation_inputs(trailing_pe=8.0, trailing_eps=80.0))
    assert any("not by itself a reason to buy" in note for note in assessment.observations)


def test_the_summary_refuses_to_call_a_multiple_justified():
    assessment = assess()
    assert "do not say whether that price is justified" in assessment.summary


# --------------------------------------------------------------------------- #
# Market capitalisation
# --------------------------------------------------------------------------- #
def test_market_cap_band_is_reported_as_approximate():
    assessment = assess()
    assert assessment.market_cap == 70_000_000_000.0
    assert assessment.market_cap_band and "approx" in assessment.market_cap_band


def test_a_missing_market_cap_becomes_a_stated_limitation():
    assessment = assess(inputs=F.valuation_inputs(market_cap=None))
    assert assessment.market_cap is None
    assert any("market capitalisation" in item for item in assessment.limitations)


# --------------------------------------------------------------------------- #
# Peers
# --------------------------------------------------------------------------- #
def test_a_peer_median_needs_at_least_the_minimum_number_of_peers():
    too_few = {
        f"PEER{i}": F.valuation_inputs(trailing_pe=20.0 + i)
        for i in range(MIN_PEERS - 1)
    }
    assessment = assess(peer_valuations=too_few)
    for peer in assessment.peers:
        assert peer.position is None
        assert str(MIN_PEERS) in peer.reason


def test_enough_peers_produce_a_position_and_name_the_peers_used():
    enough = {
        f"PEER{i}": F.valuation_inputs(trailing_pe=20.0 + i, price_to_book=3.0)
        for i in range(MIN_PEERS + 1)
    }
    assessment = assess(peer_valuations=enough)
    by_key = {p.key: p for p in assessment.peers}
    assert by_key["pe"].position == "in line with peers"
    assert by_key["pb"].position == "more expensive than peers"
    assert len(by_key["pe"].peers_used) == MIN_PEERS + 1


def test_no_peers_supplied_means_no_peer_claim():
    assert assess().peers == [] or all(p.position is None for p in assess().peers)


# --------------------------------------------------------------------------- #
# Historical
# --------------------------------------------------------------------------- #
def test_historical_pe_uses_real_closes_at_real_period_ends():
    # Daily closes spanning every fiscal-year end in the fixture.
    start = min(F.FY_ENDS) - timedelta(days=30)
    days = (date(2025, 4, 30) - start).days
    history = [(start + timedelta(days=i), 500.0 + i * 0.5) for i in range(days)]
    assessment = assess(price_history=history)
    historical = assessment.historical[0]
    assert historical.samples, "a sample per annual period was expected"
    assert historical.sample_median is not None
    assert "not a valuation band" in historical.limitation


def test_historical_pe_refuses_without_price_history():
    historical = assess().historical[0]
    assert historical.sample_median is None
    assert "price history" in historical.reason


def test_historical_pe_refuses_on_quarterly_statements():
    historical = assess(statements=F.quarterly_company()).historical[0]
    assert historical.sample_median is None
    assert "annual" in historical.reason


# --------------------------------------------------------------------------- #
# Refusals
# --------------------------------------------------------------------------- #
def test_no_valuation_inputs_means_no_valuation():
    assessment = assess_valuation("X", None)
    assert assessment.multiples == []
    assert "not a valuation" in assessment.summary
    assert assessment.limitations


def test_a_stock_with_no_computable_multiple_is_unmeasured_not_cheap():
    assessment = assess_valuation(
        "X",
        F.valuation_inputs(
            trailing_pe=None, trailing_eps=None, price_to_book=None,
            ev_to_ebitda=None, price=None, reported_peg=None,
        ),
        None,
    )
    assert "unmeasured" in assessment.summary
