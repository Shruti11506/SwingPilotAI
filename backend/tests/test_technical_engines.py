"""Trend, momentum, volume, structure, support/resistance and volatility."""

import math

from app.technical.momentum import analyse_momentum
from app.technical.sr import find_zones
from app.technical.structure import analyse_structure, find_swings
from app.technical.trend import analyse_trend
from app.technical.volatility import analyse_stock_volatility
from app.technical.volume import analyse_volume
from tests.fixtures.market import make_bars, surging_volumes, trending, wavy


def rising(n=300, drift=0.003, amp=0.03, period=22):
    return [100 * ((1 + drift) ** i) * (1 + amp * math.sin(2 * math.pi * i / period)) for i in range(n)]


def falling(n=300):
    return rising(n, drift=-0.003)


# --- structure ---------------------------------------------------------------
def test_swing_detection_requires_the_full_window():
    assert find_swings(make_bars(trending(n=8)), 5) == []


def test_uptrend_structure_is_detected_with_higher_highs_and_lows():
    result = analyse_structure(make_bars(rising()))
    assert result.classification == "uptrend"
    assert result.higher_highs and result.higher_lows
    assert result.confirmed is True


def test_downtrend_structure_is_detected():
    result = analyse_structure(make_bars(falling()))
    assert result.classification == "downtrend"
    assert result.lower_highs and result.lower_lows


def test_structure_reports_tentative_when_few_swings_exist():
    result = analyse_structure(make_bars(wavy(n=40, amplitude=5.0, period=18)))
    assert result.confirmed is False or result.classification == "unknown"


def test_structure_is_unknown_without_enough_candles():
    result = analyse_structure(make_bars(trending(n=9)))
    assert result.classification == "unknown"
    assert result.unavailable


# --- trend --------------------------------------------------------------------
def test_trend_classifies_rising_and_falling_markets():
    assert analyse_trend(make_bars(rising())).classification in ("bullish", "strong_bullish")
    assert analyse_trend(make_bars(falling())).classification in ("bearish", "strong_bearish")


def test_trend_uses_more_than_one_input():
    result = analyse_trend(make_bars(rising()))
    assert len([c for c in result.components if c.score is not None]) >= 4


def test_trend_confidence_falls_when_history_is_short():
    short = analyse_trend(make_bars(trending(n=30)))
    full = analyse_trend(make_bars(rising()))
    assert short.confidence < full.confidence


def test_trend_reports_adx_strength_separately_from_direction():
    result = analyse_trend(make_bars(rising()))
    assert result.adx is not None
    assert result.trend_strength in ("weak", "moderate", "strong", "very strong")


def test_trend_is_deterministic():
    bars = make_bars(rising())
    assert analyse_trend(bars).score == analyse_trend(bars).score


# --- momentum -----------------------------------------------------------------
def test_overbought_in_an_uptrend_is_not_called_bearish():
    result = analyse_momentum(make_bars(trending(n=200, drift=0.006)), "strong_bullish")
    assert result.rsi_zone == "overbought"
    text = result.rsi_interpretation.lower()
    assert "not a sell signal" in text
    assert result.classification != "negative"


def test_oversold_in_a_downtrend_is_not_called_bullish():
    result = analyse_momentum(make_bars(trending(n=200, drift=-0.006)), "strong_bearish")
    assert result.rsi_zone == "oversold"
    assert "does not mean cheap" in result.rsi_interpretation.lower()


def test_momentum_needs_history():
    result = analyse_momentum(make_bars(trending(n=10)))
    assert result.score is None
    assert result.unavailable


def test_macd_values_are_carried_into_momentum():
    result = analyse_momentum(make_bars(rising()), "bullish")
    assert result.macd_histogram is not None
    assert result.histogram_trend in ("expanding", "contracting")


# --- volume -------------------------------------------------------------------
def test_volume_expansion_on_a_down_candle_is_not_bullish():
    closes = [100 * (0.99 ** i) for i in range(120)]
    result = analyse_volume(make_bars(closes, volumes=surging_volumes(120, 1_000_000, 3.0)))
    assert result.classification == "strong_expansion"
    assert any("not bullish" in c for c in result.conflicts)


def test_volume_expansion_on_an_up_candle_confirms():
    result = analyse_volume(
        make_bars(trending(n=120, drift=0.004), volumes=surging_volumes(120, 1_000_000, 3.0))
    )
    assert result.confirms_price is True


def test_breakout_volume_below_threshold_is_flagged():
    result = analyse_volume(make_bars(trending(n=120, drift=0.004)), recent_breakout=True)
    assert result.breakout_confirmed is False
    assert any("below the 1.5x" in c for c in result.conflicts)


def test_missing_volume_is_unavailable_not_zero():
    bars = make_bars(trending(n=60))
    for bar in bars:
        object.__setattr__(bar, "volume", None)
    result = analyse_volume(bars)
    assert result.classification == "unavailable"
    assert result.relative is None


# --- support / resistance ------------------------------------------------------
def test_zones_are_ranges_with_touches_and_strength():
    result = find_zones(make_bars(wavy(n=300, amplitude=8.0, period=25)))
    zones = result.support + result.resistance
    assert zones
    for zone in zones:
        assert zone.upper >= zone.lower
        assert zone.touches >= 1
        assert 0.0 <= zone.strength <= 100.0


def test_support_sits_below_price_and_resistance_above():
    result = find_zones(make_bars(wavy(n=300, amplitude=8.0, period=25)))
    for zone in result.support:
        assert zone.mid < result.price
    for zone in result.resistance:
        assert zone.mid > result.price


def test_zone_count_is_bounded():
    result = find_zones(make_bars(wavy(n=400, amplitude=9.0, period=17)))
    assert len(result.support) <= 4 and len(result.resistance) <= 4


def test_tolerance_comes_from_atr_and_is_documented():
    result = find_zones(make_bars(wavy(n=300, amplitude=8.0, period=25)))
    assert result.tolerance_pct is not None
    assert "ATR" in result.method or "fallback" in result.method


def test_monotonic_series_produces_no_zones():
    result = find_zones(make_bars(trending(n=300, drift=0.004)))
    assert result.support == [] and result.resistance == []
    assert result.unavailable


def test_short_history_is_unavailable():
    assert find_zones(make_bars(trending(n=15))).unavailable


# --- volatility ------------------------------------------------------------------
def test_volatility_reports_bands_and_daily_range():
    result = analyse_stock_volatility(make_bars(rising()))
    assert result.classification in ("low", "normal", "elevated", "high", "extreme")
    assert result.average_daily_range_pct is not None
    assert result.thresholds


def test_volatility_states_it_is_not_direction():
    result = analyse_stock_volatility(make_bars(rising()))
    assert any("not which way" in e for e in result.evidence)


def test_volatility_needs_history():
    assert analyse_stock_volatility(make_bars(trending(n=10))).classification == "unavailable"
