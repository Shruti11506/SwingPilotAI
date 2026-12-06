"""Trend classification and weekly aggregation."""

from app.analysis.trend import TREND_WEIGHTS, classify_trend, describe_structure, to_weekly
from tests.fixtures.market import make_bars, trending, wavy


def test_trend_weights_sum_to_one():
    assert round(sum(TREND_WEIGHTS.values()), 6) == 1.0


def test_rising_series_classifies_bullish():
    result = classify_trend(make_bars(trending(drift=0.004)))
    assert result.classification in ("bullish", "strong_bullish")
    assert result.score > 0


def test_falling_series_classifies_bearish():
    result = classify_trend(make_bars(trending(drift=-0.004)))
    assert result.classification in ("bearish", "strong_bearish")
    assert result.score < 0


def test_classification_is_deterministic():
    bars = make_bars(wavy())
    assert classify_trend(bars).score == classify_trend(bars).score


def test_two_bars_is_flagged_as_insufficient_rather_than_guessed():
    result = classify_trend(make_bars([100.0, 101.0]))
    assert result.insufficient_data is True
    assert result.classification == "neutral"


def test_evidence_is_always_provided():
    assert classify_trend(make_bars(trending())).evidence


def test_structure_detects_an_oscillating_range():
    assert describe_structure(make_bars(wavy())) in (
        "consolidation",
        "mixed",
        "expanding_range",
        "higher_highs_higher_lows",
        "lower_highs_lower_lows",
    )


def test_weekly_aggregation_collapses_days_into_weeks():
    daily = make_bars(trending(n=70))
    weekly = to_weekly(daily)
    assert 8 <= len(weekly) <= 12
    assert weekly[0].high >= weekly[0].close
    assert weekly[-1].day == daily[-1].day
