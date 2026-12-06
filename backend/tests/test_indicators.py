"""Indicator maths."""

import pytest

from app.analysis.indicators import (
    atr,
    ema,
    ema_series,
    historical_volatility,
    pct_change,
    percentile_rank,
)
from tests.fixtures.market import make_bars


def test_ema_matches_manual_calculation():
    # Seed = SMA of the first 3 values = 2.0, then k = 2/(3+1) = 0.5:
    #   4 -> 4(0.5) + 2(0.5) = 3.0
    #   5 -> 5(0.5) + 3(0.5) = 4.0
    values = [1.0, 2.0, 3.0, 4.0, 5.0]
    assert ema(values, 3) == pytest.approx(4.0)


def test_ema_returns_none_when_history_is_too_short():
    assert ema([1.0, 2.0], 50) is None


def test_ema_series_is_aligned_and_none_before_the_seed():
    out = ema_series([1.0, 2.0, 3.0, 4.0], 3)
    assert out[0] is None and out[1] is None
    assert out[2] == pytest.approx(2.0)
    assert len(out) == 4


def test_atr_of_constant_range_equals_that_range():
    bars = make_bars([100.0] * 40, spread=0.01)  # high/low = +/-1% of 100
    assert atr(bars, 14) == pytest.approx(2.0, abs=1e-6)


def test_atr_needs_more_bars_than_its_period():
    assert atr(make_bars([100.0] * 5), 14) is None


def test_pct_change_guards_divide_by_zero():
    assert pct_change(10.0, 0.0) is None
    assert pct_change(None, 5.0) is None
    assert pct_change(110.0, 100.0) == pytest.approx(10.0)


def test_historical_volatility_is_zero_for_a_flat_series():
    assert historical_volatility([100.0] * 40, 20) == pytest.approx(0.0)


def test_percentile_rank_bounds():
    population = [float(x) for x in range(100)]
    assert percentile_rank(0.0, population) < 5
    assert percentile_rank(99.0, population) > 95
    assert percentile_rank(None, population) is None
