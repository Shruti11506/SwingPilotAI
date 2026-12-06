"""Screening metrics: real values, or None with a stated reason."""

from app.scanner.metrics import compute_metrics
from tests.fixtures.market import make_series, trending


def test_full_history_populates_every_core_metric():
    m = compute_metrics(
        make_series("A.NS", trending(n=300, drift=0.003)),
        {"1d": 0.1, "1w": 0.5, "1m": 2.0, "3m": 5.0},
    )
    assert m.price is not None
    assert m.ema20 and m.ema50 and m.ema200
    assert m.rsi14 is not None
    assert m.atr_pct is not None
    assert m.relative_volume is not None
    assert m.relative_strength["1m"] is not None
    assert m.high_52w is not None
    assert m.missing == []


def test_short_history_leaves_metrics_none_and_records_why():
    m = compute_metrics(make_series("B.NS", [100.0, 101.0]), None)
    assert m.price == 101.0
    assert m.ema50 is None
    assert m.rsi14 is None
    assert m.atr_pct is None
    assert len(m.missing) >= 3


def test_no_bars_has_no_core_data():
    m = compute_metrics(make_series("C.NS", []), None)
    assert m.has_core_data is False
    assert m.price is None
    assert m.missing


def test_relative_strength_absent_without_a_benchmark():
    m = compute_metrics(make_series("D.NS", trending(n=300)), None)
    assert m.relative_strength == {}
    assert any("Relative strength" in note for note in m.missing)


def test_metrics_are_deterministic():
    series = make_series("E.NS", trending(n=300, drift=0.002))
    assert compute_metrics(series, None).trend_score == compute_metrics(series, None).trend_score
