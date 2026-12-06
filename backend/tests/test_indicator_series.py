"""Moving averages, series, slopes and distances (Phase 4, section 5A-B)."""

import pytest

from app.analysis.indicators import (
    distance_pct,
    ema_series,
    rsi_series,
    slope_pct,
    sma,
    sma_series,
)


def test_sma_is_the_plain_mean_of_the_window():
    assert sma([1.0, 2.0, 3.0, 4.0], 2) == pytest.approx(3.5)
    assert sma([2.0, 4.0, 6.0], 3) == pytest.approx(4.0)


def test_sma_returns_none_when_history_is_too_short():
    assert sma([1.0, 2.0], 50) is None


def test_sma_series_is_aligned_and_none_before_the_window():
    out = sma_series([1.0, 2.0, 3.0, 4.0], 3)
    assert out[0] is None and out[1] is None
    assert out[2] == pytest.approx(2.0)
    assert out[3] == pytest.approx(3.0)
    assert len(out) == 4


def test_sma_series_matches_pointwise_sma():
    values = [float(x) for x in range(1, 40)]
    series = sma_series(values, 10)
    for i in range(9, len(values)):
        assert series[i] == pytest.approx(sma(values[: i + 1], 10))


def test_ema_series_matches_pointwise_ema():
    from app.analysis.indicators import ema

    values = [float(x) for x in range(1, 40)]
    series = ema_series(values, 10)
    for i in range(9, len(values)):
        assert series[i] == pytest.approx(ema(values[: i + 1], 10))


def test_rsi_series_is_aligned_and_bounded():
    values = [100.0 + (i % 5) - 2 for i in range(60)]
    series = rsi_series(values, 14)
    assert len(series) == len(values)
    assert all(v is None for v in series[:14])
    assert all(0.0 <= v <= 100.0 for v in series[14:] if v is not None)


def test_rsi_series_final_value_matches_the_scalar_rsi():
    from app.analysis.indicators import rsi

    values = [100.0 * (1.01 ** i) if i % 3 else 100.0 * (0.995 ** i) for i in range(60)]
    assert rsi_series(values, 14)[-1] == pytest.approx(rsi(values, 14))


def test_rsi_series_too_short_is_all_none():
    assert rsi_series([1.0, 2.0, 3.0], 14) == [None, None, None]


def test_slope_is_positive_for_a_rising_average():
    rising = sma_series([100.0 * (1.01 ** i) for i in range(60)], 20)
    assert slope_pct(rising, 10) > 0


def test_slope_is_negative_for_a_falling_average():
    falling = sma_series([100.0 * (0.99 ** i) for i in range(60)], 20)
    assert slope_pct(falling, 10) < 0


def test_slope_is_about_zero_for_a_flat_average():
    flat = sma_series([100.0] * 60, 20)
    assert slope_pct(flat, 10) == pytest.approx(0.0, abs=1e-9)


def test_slope_needs_enough_points():
    assert slope_pct(sma_series([100.0] * 25, 20), 10) is None


def test_distance_pct_signs_and_guards():
    assert distance_pct(110.0, 100.0) == pytest.approx(10.0)
    assert distance_pct(90.0, 100.0) == pytest.approx(-10.0)
    assert distance_pct(None, 100.0) is None
    assert distance_pct(100.0, 0.0) is None
