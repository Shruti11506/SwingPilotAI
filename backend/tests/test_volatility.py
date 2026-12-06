"""Volatility classification and its independence from direction."""

from app.analysis.volatility import analyse_volatility
from tests.fixtures.market import make_bars, trending


def test_insufficient_history_is_unavailable():
    result = analyse_volatility(make_bars([100.0] * 5))
    assert result.classification == "unavailable"
    assert result.unavailable


def test_atr_and_percentile_are_computed_with_enough_history():
    result = analyse_volatility(make_bars(trending(n=300, drift=0.001)))
    assert result.atr_pct is not None
    assert result.percentile is not None
    assert result.classification != "unavailable"
    assert result.implication


def test_volatility_is_driven_by_range_not_direction():
    """A wide-ranging rising market is more volatile than a quiet falling one."""
    wide_up = analyse_volatility(make_bars(trending(n=300, drift=0.002), spread=0.04))
    quiet_down = analyse_volatility(make_bars(trending(n=300, drift=-0.002), spread=0.002))
    assert wide_up.atr_pct > quiet_down.atr_pct


def test_classification_vocabulary_contains_no_direction():
    """Nothing in a volatility reading may imply bullish or bearish."""
    result = analyse_volatility(make_bars(trending(n=300, drift=-0.004), spread=0.03))
    assert result.classification in ("low", "normal", "elevated", "high", "extreme")
    text = (result.label + result.implication).lower()
    assert "bear" not in text and "bull" not in text


def test_missing_vix_is_reported_not_invented():
    result = analyse_volatility(make_bars(trending(n=300)))
    assert result.vix is None
    assert any("VIX" in note for note in result.unavailable)


def test_vix_is_used_when_supplied():
    result = analyse_volatility(
        make_bars(trending(n=300)), vix_bars=make_bars([12.0, 13.5])
    )
    assert result.vix == 13.5
    assert result.vix_change_pct == 12.5
