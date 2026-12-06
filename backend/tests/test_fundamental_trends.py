"""Phase 5 step 2: multi-period trend detection.

A trend claim is only as good as the number of periods behind it, so these
tests pin down both the verdict and the refusal: one period produces "unknown",
never a direction.
"""

from app.fundamentals.trends import (
    MAJOR_VARIATION_PCT,
    analyse_trends,
    trend_summary,
)
from tests.fixtures import financials as F


def findings_by_key(statements):
    return {f.key: f for f in analyse_trends(statements)}


# --------------------------------------------------------------------------- #
# Direction
# --------------------------------------------------------------------------- #
def test_rising_revenue_and_profit_are_reported_as_improving():
    found = findings_by_key(F.growing_company())
    for key in ("revenue_trend", "net_income_trend", "operating_income_trend"):
        assert found[key].direction == "improving"
        assert found[key].periods_used == 4


def test_falling_revenue_and_profit_are_reported_as_deteriorating():
    found = findings_by_key(F.deteriorating_company())
    for key in ("revenue_trend", "net_income_trend"):
        assert found[key].direction == "deteriorating"


def test_margins_are_tracked_separately_from_absolute_profit():
    improving = findings_by_key(F.growing_company())
    worsening = findings_by_key(F.deteriorating_company())
    assert improving["operating_margin_trend"].direction == "improving"
    assert improving["net_margin_trend"].direction == "improving"
    assert worsening["operating_margin_trend"].direction == "deteriorating"


def test_returns_on_capital_are_tracked():
    worsening = findings_by_key(F.deteriorating_company())
    assert worsening["roe_trend"].direction == "deteriorating"
    assert worsening["roce_trend"].direction == "deteriorating"


def test_rising_debt_is_detected():
    worsening = findings_by_key(F.deteriorating_company())
    assert worsening["total_debt_trend"].direction == "deteriorating"
    assert worsening["debt_to_equity_trend"].direction == "deteriorating"


def test_cash_flow_deterioration_is_detected():
    worsening = findings_by_key(F.deteriorating_company())
    assert worsening["operating_cash_flow_trend"].direction == "deteriorating"
    assert worsening["cash_conversion"].direction == "deteriorating"


def test_weak_cash_conversion_is_explained_with_its_own_figures():
    conversion = findings_by_key(F.deteriorating_company())["cash_conversion"]
    assert "cash" in conversion.explanation.lower()
    assert conversion.evidence, "a finding must carry the series it was derived from"


# --------------------------------------------------------------------------- #
# Earnings consistency - direction before swing size
# --------------------------------------------------------------------------- #
def test_profit_that_rose_every_period_is_consistent_not_volatile():
    # A compounding company must not be marked down for compounding: large but
    # same-direction moves are growth, not inconsistency.
    consistency = findings_by_key(F.growing_company())["earnings_consistency"]
    assert consistency.direction == "improving"
    assert "one direction" in consistency.explanation


def test_profit_that_fell_every_period_is_deteriorating():
    consistency = findings_by_key(F.deteriorating_company())["earnings_consistency"]
    assert consistency.direction == "deteriorating"


def test_profit_that_changes_direction_with_big_swings_is_volatile():
    swinging = F.statements(
        [
            F.period(F.FY_ENDS[0], revenue=1000.0, net_income=100.0),
            F.period(F.FY_ENDS[1], revenue=1000.0, net_income=40.0),
            F.period(F.FY_ENDS[2], revenue=1000.0, net_income=95.0),
            F.period(F.FY_ENDS[3], revenue=1000.0, net_income=35.0),
        ]
    )
    consistency = findings_by_key(swinging)["earnings_consistency"]
    assert consistency.direction == "volatile"
    assert consistency.strength == "weak"


def test_a_loss_making_period_dominates_the_consistency_verdict():
    loss = F.statements(
        [
            F.period(F.FY_ENDS[0], revenue=1000.0, net_income=50.0),
            F.period(F.FY_ENDS[1], revenue=1000.0, net_income=-30.0),
            F.period(F.FY_ENDS[2], revenue=1000.0, net_income=60.0),
        ]
    )
    consistency = findings_by_key(loss)["earnings_consistency"]
    assert consistency.direction == "deteriorating"
    assert "loss" in consistency.explanation.lower()


# --------------------------------------------------------------------------- #
# Profit unsupported by cash, and major variations
# --------------------------------------------------------------------------- #
def test_profit_growth_without_cash_flow_support_is_flagged():
    diverging = F.statements(
        [
            F.period(F.FY_ENDS[0], revenue=1000.0, net_income=200.0, operating_cash_flow=20.0),
            F.period(F.FY_ENDS[1], revenue=900.0, net_income=150.0, operating_cash_flow=60.0),
            F.period(F.FY_ENDS[2], revenue=800.0, net_income=110.0, operating_cash_flow=95.0),
            F.period(F.FY_ENDS[3], revenue=700.0, net_income=80.0, operating_cash_flow=85.0),
        ]
    )
    divergence = findings_by_key(diverging)["profit_vs_cash_divergence"]
    assert divergence.direction == "deteriorating"


def test_a_major_quarterly_variation_is_reported_but_not_diagnosed():
    found = findings_by_key(F.deteriorating_company())
    variation = found["net_income_major_variation"]
    assert variation.periods_used >= 3
    assert f"{MAJOR_VARIATION_PCT:.0f}" in variation.explanation or "25" in variation.explanation


# --------------------------------------------------------------------------- #
# Refusals
# --------------------------------------------------------------------------- #
def test_one_period_cannot_establish_a_trend():
    for finding in analyse_trends(F.single_period()):
        assert finding.direction == "unknown"
        assert finding.confidence == "low"


def test_no_statements_produce_no_trend_claims():
    for finding in analyse_trends(F.empty_statements()):
        assert finding.direction == "unknown"


def test_none_is_handled_without_raising():
    for finding in analyse_trends(None):
        assert finding.direction == "unknown"


def test_every_finding_explains_itself():
    for finding in analyse_trends(F.growing_company()):
        assert finding.explanation, f"{finding.key} has no explanation"
        assert finding.confidence in {"low", "medium", "high"}


def test_trend_summary_counts_every_finding():
    findings = analyse_trends(F.deteriorating_company())
    summary = trend_summary(findings)
    assert sum(summary.values()) == len(findings)
    assert summary["deteriorating"] > summary["improving"]
