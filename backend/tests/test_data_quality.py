"""Candle hygiene: bad data is removed and reported, never repaired."""

from datetime import date, timedelta

from app.analysis.quality import clean_bars
from app.data.base import Bar
from tests.fixtures.market import make_bars, trending

TODAY = date(2024, 10, 27)


def test_clean_history_passes_untouched():
    bars = make_bars(trending(n=300, drift=0.002))
    cleaned, quality = clean_bars(bars, today=TODAY)
    assert quality.status == "ok"
    assert len(cleaned) == len(bars)
    assert quality.dropped_invalid == 0
    assert quality.issues == []


def test_empty_input_is_unusable():
    cleaned, quality = clean_bars([], today=TODAY)
    assert cleaned == []
    assert quality.status == "unusable"
    assert quality.cannot_calculate


def test_non_finite_prices_are_dropped_and_counted():
    bars = make_bars(trending(n=100))
    bars.append(Bar(day=bars[-1].day + timedelta(days=1), open=float("nan"),
                    high=float("inf"), low=1.0, close=float("nan")))
    cleaned, quality = clean_bars(bars, today=TODAY)
    assert quality.dropped_invalid == 1
    assert len(cleaned) == len(bars) - 1
    assert any("non-finite" in i for i in quality.issues)


def test_negative_and_zero_prices_are_dropped():
    bars = make_bars(trending(n=50))
    bars.append(Bar(day=bars[-1].day + timedelta(days=1), open=-5, high=-1, low=-9, close=-5))
    bars.append(Bar(day=bars[-1].day + timedelta(days=2), open=0, high=0, low=0, close=0))
    _cleaned, quality = clean_bars(bars, today=TODAY)
    assert quality.dropped_invalid == 2


def test_inconsistent_candle_is_dropped():
    """A high below the low, or a close outside the range, is not a real candle."""
    bars = make_bars(trending(n=50))
    bars.append(Bar(day=bars[-1].day + timedelta(days=1), open=100, high=90, low=95, close=97))
    _cleaned, quality = clean_bars(bars, today=TODAY)
    assert quality.dropped_invalid == 1


def test_duplicate_sessions_are_removed():
    bars = make_bars(trending(n=50))
    bars.append(Bar(day=bars[-1].day, open=1, high=2, low=0.5, close=1.5))
    cleaned, quality = clean_bars(bars, today=TODAY)
    assert quality.dropped_duplicate == 1
    assert len({b.day for b in cleaned}) == len(cleaned)


def test_bars_are_sorted_into_chronological_order():
    bars = make_bars(trending(n=30))
    shuffled = [bars[5], bars[0], bars[20], *bars[1:5], *bars[6:20], *bars[21:]]
    cleaned, _quality = clean_bars(shuffled, today=TODAY)
    assert [b.day for b in cleaned] == sorted(b.day for b in cleaned)


def test_gaps_are_reported_not_filled():
    bars = make_bars(trending(n=40))
    far = Bar(day=bars[-1].day + timedelta(days=30), open=100, high=101, low=99, close=100)
    cleaned, quality = clean_bars([*bars, far], today=far.day)
    assert quality.gaps_detected == 1
    assert any("no candles are synthesised" in i for i in quality.issues)
    # The gap is left as a gap: no interpolated sessions appear.
    assert len(cleaned) == len(bars) + 1


def test_stale_data_is_flagged():
    _cleaned, quality = clean_bars(make_bars(trending(n=50)), today=date(2026, 11, 29))
    assert quality.stale is True
    assert quality.status in ("degraded", "insufficient")
    assert any("days old" in i for i in quality.issues)


def test_short_history_is_degraded_and_says_what_is_missing():
    _cleaned, quality = clean_bars(make_bars(trending(n=60)), today=TODAY)
    assert quality.status == "degraded"
    assert any("200-period" in c for c in quality.cannot_calculate)


def test_single_candle_is_insufficient():
    _cleaned, quality = clean_bars(make_bars([100.0]), today=date(2024, 1, 1))
    assert quality.status == "insufficient"
    assert quality.usable is False


def test_possible_unadjusted_corporate_action_is_flagged():
    closes = [100.0] * 30 + [50.0] * 30   # a 1:2 split the provider did not adjust
    _cleaned, quality = clean_bars(make_bars(closes), today=date(2024, 3, 1))
    assert any("corporate action" in i for i in quality.issues)


def test_quality_reports_the_window_it_covers():
    bars = make_bars(trending(n=100))
    _cleaned, quality = clean_bars(bars, today=TODAY)
    assert quality.first_day == bars[0].day
    assert quality.last_day == bars[-1].day
    assert quality.bars_in == 100 and quality.bars_out == 100
