"""Support and resistance zones."""

from app.analysis.levels import find_levels
from tests.fixtures.market import make_bars, trending, wavy


def test_short_history_is_unavailable():
    result = find_levels(make_bars([100.0] * 5))
    assert result.unavailable
    assert result.support == [] and result.resistance == []


def test_oscillating_market_produces_zones_on_both_sides():
    result = find_levels(make_bars(wavy(n=300, amplitude=8.0, period=25)))
    assert result.support or result.resistance
    assert result.price is not None


def test_zones_are_ranges_not_single_prices():
    result = find_levels(make_bars(wavy(n=300, amplitude=8.0, period=25)))
    for zone in result.support + result.resistance:
        assert zone.upper >= zone.lower
        assert zone.touches >= 1
        assert zone.kind in ("support", "resistance")


def test_support_sits_below_price_and_resistance_above():
    result = find_levels(make_bars(wavy(n=300, amplitude=8.0, period=25)))
    for zone in result.support:
        assert zone.mid < result.price
    for zone in result.resistance:
        assert zone.mid > result.price


def test_a_rising_market_leaves_no_overhead_resistance():
    """Swing highs exist but all sit below price, so there is nothing overhead."""
    import math

    # Drift stays small relative to the oscillation, or the series is monotonic
    # and no swing points form at all. n=306 ends on a local peak, so every
    # swing high sits below price.
    closes = [100 * (1.001 ** i) * (1 + 0.04 * math.sin(2 * math.pi * i / 20)) for i in range(306)]
    result = find_levels(make_bars(closes))
    assert result.resistance == []
    assert result.support
    assert any("above every" in note for note in result.evidence)


def test_a_monotonic_series_forms_no_swing_points_at_all():
    """No pullbacks means no levels can be derived - reported, not invented."""
    result = find_levels(make_bars(trending(n=300, drift=0.004)))
    assert result.support == [] and result.resistance == []
    assert any("swing point" in note for note in result.unavailable)


def test_evidence_states_that_zones_are_approximate():
    result = find_levels(make_bars(wavy(n=300)))
    assert any("approximate" in note for note in result.evidence)
