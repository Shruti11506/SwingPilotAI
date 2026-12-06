"""Breadth calculations and the missing-vs-zero distinction."""

from app.analysis.breadth import compute_breadth
from tests.fixtures.market import make_series, trending


def _universe(up: int, down: int, n: int = 300):
    members = {}
    for i in range(up):
        members[f"UP{i}"] = make_series(f"UP{i}", trending(n=n, drift=0.004))
    for i in range(down):
        members[f"DN{i}"] = make_series(f"DN{i}", trending(n=n, drift=-0.004))
    return members


def test_advance_decline_counts_are_exact():
    result = compute_breadth(_universe(7, 3), universe_size=10)
    assert result.advancing == 7
    assert result.declining == 3
    assert result.unchanged == 0
    assert result.advance_decline_ratio == round(7 / 3, 3)


def test_percent_above_ema_is_a_real_percentage():
    result = compute_breadth(_universe(8, 2), universe_size=10)
    assert result.pct_above_ema["ema50"] == 80.0


def test_strong_participation_when_most_stocks_are_above_their_average():
    result = compute_breadth(_universe(9, 1), universe_size=10)
    assert result.participation == "strong"
    assert result.score is not None and result.score > 0


def test_deteriorating_participation_when_few_are():
    result = compute_breadth(_universe(1, 9), universe_size=10)
    assert result.participation in ("weak", "deteriorating")
    assert result.score is not None and result.score < 0


def test_no_data_is_unavailable_not_zero():
    result = compute_breadth({}, universe_size=100)
    assert result.participation == "unavailable"
    assert result.advancing is None
    assert result.pct_above_ema == {}
    assert result.unavailable


def test_short_history_marks_metrics_unavailable_rather_than_zero():
    members = {"X": make_series("X", [100.0, 101.0])}
    result = compute_breadth(members, universe_size=1)
    assert result.advancing == 1
    assert result.pct_above_ema.get("ema50") is None
    assert result.new_52w_highs is None
    assert any("52-week" in note for note in result.unavailable)


def test_partial_coverage_is_reported():
    result = compute_breadth(_universe(5, 5), universe_size=100)
    assert result.symbols_with_data == 10
    assert result.universe_size == 100
    assert any("10 of 100" in note for note in result.evidence)


def test_undefined_ratio_when_nothing_declines():
    result = compute_breadth(_universe(5, 0), universe_size=5)
    assert result.advance_decline_ratio is None
