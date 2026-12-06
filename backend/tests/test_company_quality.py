"""Phase 5 step 2: the company-quality framework.

The score has to be explainable and it must never read as a probability. These
tests check the weighting, the renormalisation when data is missing, and the
refusal to score a company whose statements were never retrieved.
"""

from app.fundamentals.quality import (
    MIN_COVERAGE_FOR_CONFIDENCE,
    SCORE_DISCLAIMER,
    WEIGHTS,
    assess_quality,
    band_score,
)
from app.fundamentals.trends import analyse_trends
from tests.fixtures import financials as F


def assess(statements):
    return assess_quality(statements.symbol, statements, analyse_trends(statements))


# --------------------------------------------------------------------------- #
# Framework
# --------------------------------------------------------------------------- #
def test_weights_sum_to_one_hundred():
    assert sum(WEIGHTS.values()) == 100.0


def test_every_component_in_the_brief_is_scored():
    assert set(WEIGHTS) == {
        "profitability",
        "growth",
        "stability",
        "capital_efficiency",
        "cash_flow_quality",
        "earnings_consistency",
    }


def test_the_score_is_never_described_as_a_probability():
    quality = assess(F.growing_company())
    assert quality.disclaimer == SCORE_DISCLAIMER
    lowered = SCORE_DISCLAIMER.lower()
    assert "not a probability" in lowered
    assert "recommendation" in lowered


def test_band_score_maps_ascending_bands():
    bands = ((0, 5.0), (10, 50.0), (20, 80.0))
    assert band_score(-5, bands, 95.0) == 5.0
    assert band_score(5, bands, 95.0) == 50.0
    assert band_score(15, bands, 95.0) == 80.0
    assert band_score(25, bands, 95.0) == 95.0
    assert band_score(None, bands, 95.0) is None


# --------------------------------------------------------------------------- #
# Scoring
# --------------------------------------------------------------------------- #
def test_a_strong_company_scores_above_a_deteriorating_one():
    strong = assess(F.growing_company())
    weak = assess(F.deteriorating_company())
    assert strong.score is not None and weak.score is not None
    assert strong.score > weak.score + 20
    assert strong.band in {"strong", "adequate"}
    assert weak.band in {"weak", "poor"}


def test_the_score_stays_inside_zero_to_one_hundred():
    for statements in (F.growing_company(), F.deteriorating_company()):
        score = assess(statements).score
        assert score is not None and 0.0 <= score <= 100.0


def test_every_component_carries_its_weight_and_its_signals():
    quality = assess(F.growing_company())
    assert len(quality.components) == len(WEIGHTS)
    for component in quality.components:
        assert component.weight == WEIGHTS[component.key]
        assert component.signals, f"{component.key} has no supporting signals"
        assert component.detail


def test_positives_and_negatives_quote_the_figure_behind_them():
    strong = assess(F.growing_company())
    weak = assess(F.deteriorating_company())
    assert strong.positives and not strong.negatives
    assert weak.negatives
    assert any("%" in item for item in strong.positives)


def test_coverage_is_reported_so_a_thin_score_can_be_discounted():
    full = assess(F.growing_company())
    assert full.coverage == 1.0
    assert full.confidence == "high"


def test_a_sparse_company_is_scored_on_less_and_says_so():
    sparse = F.statements(
        [
            F.period(F.FY_ENDS[0], revenue=500.0, net_income=40.0),
            F.period(F.FY_ENDS[1], revenue=450.0, net_income=35.0),
        ]
    )
    quality = assess(sparse)
    assert quality.coverage < 1.0
    assert quality.missing_data, "an unmeasured component must be named"
    if quality.coverage < MIN_COVERAGE_FOR_CONFIDENCE:
        assert quality.confidence == "low"


def test_missing_components_are_excluded_rather_than_scored_zero():
    sparse = F.statements([F.period(F.FY_ENDS[0], revenue=500.0, net_income=40.0)])
    quality = assess(sparse)
    unscored = [c for c in quality.components if c.score is None]
    assert unscored, "a component with no inputs must be None, not 0"
    # Excluding them must not drag the overall score toward zero.
    assert quality.score is None or quality.score > 0.0


# --------------------------------------------------------------------------- #
# Refusals
# --------------------------------------------------------------------------- #
def test_no_statements_means_unscored_not_zero():
    quality = assess_quality("NODATA", F.empty_statements())
    assert quality.score is None
    assert quality.band == "unscored"
    assert "financial statements" in quality.missing_data
    assert "not a low-quality company" in quality.explanation


def test_none_statements_are_handled_without_raising():
    quality = assess_quality("NODATA", None)
    assert quality.score is None
    assert quality.band == "unscored"
