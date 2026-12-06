"""MACD, ATR series, ROC, Bollinger and ADX against known behaviour."""

import pytest

from app.analysis.indicators import (
    adx, atr, atr_series, bollinger, crossover, macd, relative_volume, roc,
)
from tests.fixtures.market import make_bars, surging_volumes, trending


def test_macd_is_none_without_enough_history():
    assert macd(trending(n=20)) is None


def test_macd_components_are_consistent():
    values = macd(trending(n=200, drift=0.003))
    assert values is not None
    assert values["histogram"] == pytest.approx(values["line"] - values["signal"], abs=1e-9)


def test_macd_line_is_positive_in_an_uptrend_and_negative_in_a_downtrend():
    assert macd(trending(n=200, drift=0.004))["line"] > 0
    assert macd(trending(n=200, drift=-0.004))["line"] < 0


def test_macd_series_align_with_the_price_series():
    closes = trending(n=200)
    values = macd(closes)
    for key in ("line_series", "signal_series", "histogram_series"):
        assert len(values[key]) == len(closes)


def test_crossover_detects_both_directions_and_neither():
    assert crossover([1.0, 3.0], [2.0, 2.0]) == "bullish"
    assert crossover([3.0, 1.0], [2.0, 2.0]) == "bearish"
    assert crossover([3.0, 4.0], [1.0, 2.0]) is None
    assert crossover([None, 1.0], [None, 2.0]) is None


def test_atr_series_last_value_matches_the_scalar_atr():
    bars = make_bars(trending(n=100))
    assert atr_series(bars, 14)[-1] == pytest.approx(atr(bars, 14))


def test_atr_series_is_none_before_the_first_window():
    out = atr_series(make_bars(trending(n=60)), 14)
    assert out[13] is None and out[14] is not None


def test_roc_measures_percentage_change():
    assert roc([100.0] * 10 + [110.0], 10) == pytest.approx(10.0)
    assert roc([100.0, 101.0], 10) is None


def test_bollinger_bands_bracket_the_middle():
    band = bollinger(trending(n=60, drift=0.002), 20)
    assert band["lower"] < band["middle"] < band["upper"]
    assert 0.0 <= band["percent_b"] <= 1.5


def test_bollinger_bandwidth_is_zero_for_a_flat_series():
    assert bollinger([100.0] * 40, 20)["bandwidth_pct"] == pytest.approx(0.0)


def test_bollinger_needs_a_full_window():
    assert bollinger([100.0] * 10, 20) is None


def test_adx_direction_follows_the_trend():
    up = adx(make_bars(trending(n=200, drift=0.003)), 14)
    down = adx(make_bars(trending(n=200, drift=-0.003)), 14)
    assert up["plus_di"] > up["minus_di"]
    assert down["minus_di"] > down["plus_di"]


def test_adx_is_bounded_and_needs_history():
    value = adx(make_bars(trending(n=200)), 14)
    assert 0.0 <= value["adx"] <= 100.0
    assert adx(make_bars(trending(n=20)), 14) is None


def test_relative_volume_detects_a_surge_and_handles_missing_volume():
    bars = make_bars(trending(n=60), volumes=surging_volumes(60, 1_000_000, 3.0))
    assert relative_volume(bars, 20) > 2.0
    plain = make_bars(trending(n=60))
    for bar in plain:
        object.__setattr__(bar, "volume", None)
    assert relative_volume(plain, 20) is None
