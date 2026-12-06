"""Scan orchestration: accounting, rejections, failures and determinism."""

from datetime import date

import pytest

from app.core.market_config import BROAD_INDICES
from app.data.base import DataUnavailable, ProviderStatus, RateLimited
from app.scanner.custom import CustomCriteria
from app.scanner.eligibility import EligibilityConfig
from app.scanner.engine import ScannerEngine
from tests.fixtures.market import (
    EmptyProvider,
    FakeProvider,
    make_series,
    surging_volumes,
    trending,
    wavy,
)

TODAY = date(2024, 10, 27)
BENCH = BROAD_INDICES[0].symbol


def _world():
    series = {BENCH: make_series(BENCH, trending(n=300, drift=0.0008), "NIFTY 50")}
    series["LEADER.NS"] = make_series("LEADER.NS", trending(n=300, drift=0.004), "Leader Ltd",
                                      volumes=surging_volumes(300, 2_000_000, 2.5))
    series["STEADY.NS"] = make_series("STEADY.NS", trending(n=300, drift=0.002), "Steady Ltd")
    series["LAGGARD.NS"] = make_series("LAGGARD.NS", trending(n=300, drift=-0.003), "Laggard Ltd")
    series["CHOPPY.NS"] = make_series("CHOPPY.NS", wavy(n=300, amplitude=9.0), "Choppy Ltd")
    series["PENNY.NS"] = make_series("PENNY.NS", [4.0 + i * 0.001 for i in range(300)], "Penny Ltd")
    series["THIN.NS"] = make_series("THIN.NS", trending(n=30, drift=0.002), "Thin Ltd")
    return series


SYMBOLS = ["LEADER.NS", "STEADY.NS", "LAGGARD.NS", "CHOPPY.NS", "PENNY.NS", "THIN.NS", "GHOST.NS"]


def _engine(series=None):
    return ScannerEngine(FakeProvider(series if series is not None else _world()))


def _names(series):
    return {s: series[s].name for s in SYMBOLS if s in series}


def test_every_symbol_is_accounted_for():
    series = _world()
    result = _engine(series).scan(SYMBOLS, _names(series), today=TODAY)
    assert result.passed + result.rejected == len(SYMBOLS)


def test_every_rejection_has_a_code_and_a_sentence():
    series = _world()
    result = _engine(series).scan(SYMBOLS, _names(series), today=TODAY)
    for rejection in result.rejections:
        assert rejection.code
        assert len(rejection.reason) > 10
        assert rejection.stage in ("eligibility", "criteria")


def test_missing_symbol_is_rejected_not_skipped():
    series = _world()
    result = _engine(series).scan(SYMBOLS, _names(series), today=TODAY)
    ghost = next(r for r in result.rejections if r.symbol == "GHOST.NS")
    assert ghost.code == "no_data"


def test_candidates_are_ranked_by_score_descending():
    series = _world()
    result = _engine(series).scan(SYMBOLS, _names(series), profile_key="relative_strength", today=TODAY)
    scores = [c.score.total for c in result.candidates]
    assert scores == sorted(scores, reverse=True)
    assert [c.rank for c in result.candidates] == list(range(1, len(result.candidates) + 1))


def test_limit_is_respected():
    series = _world()
    result = _engine(series).scan(SYMBOLS, _names(series), profile_key="relative_strength",
                                  limit=1, today=TODAY)
    assert len(result.candidates) <= 1


def test_scan_reports_timing_and_provenance():
    series = _world()
    result = _engine(series).scan(SYMBOLS, _names(series), today=TODAY)
    assert result.duration_ms >= 0
    assert result.finished_at >= result.started_at
    assert result.data_as_of is not None
    assert result.delayed is True
    assert result.score_disclaimer


def test_partial_data_is_not_reported_as_completed():
    series = _world()
    result = _engine(series).scan(SYMBOLS, _names(series), today=TODAY)
    assert result.status == "partial"
    assert result.failed_symbols


def test_clean_run_is_completed():
    series = _world()
    clean = ["LEADER.NS", "STEADY.NS"]
    result = _engine(series).scan(clean, _names(series), today=TODAY)
    assert result.status == "completed"


def test_total_provider_failure_yields_no_candidates():
    result = ScannerEngine(EmptyProvider()).scan(SYMBOLS, {}, today=TODAY)
    assert result.passed == 0
    assert all(r.code == "no_data" for r in result.rejections)
    assert any("Benchmark" in w for w in result.warnings)


def test_rate_limit_is_surfaced_not_swallowed():
    class RateLimitedProvider:
        def fetch_many(self, symbols, names=None, period=None):
            raise RateLimited("429 from upstream")

    result = ScannerEngine(RateLimitedProvider()).scan(SYMBOLS, {}, today=TODAY)
    assert result.provider_errors
    assert "Rate limited" in result.provider_errors[0]
    assert result.status in ("partial", "failed")


def test_provider_exception_is_surfaced():
    class BrokenProvider:
        def fetch_many(self, symbols, names=None, period=None):
            raise DataUnavailable("connection reset")

    result = ScannerEngine(BrokenProvider()).scan(SYMBOLS, {}, today=TODAY)
    assert any("Provider failure" in e for e in result.provider_errors)


def test_unknown_profile_is_rejected():
    with pytest.raises(ValueError):
        _engine().scan(SYMBOLS, {}, profile_key="nonsense", today=TODAY)


def test_custom_profile_requires_criteria():
    with pytest.raises(ValueError):
        _engine().scan(SYMBOLS, {}, profile_key="custom", custom=CustomCriteria(), today=TODAY)


def test_custom_profile_runs_with_criteria():
    series = _world()
    result = _engine(series).scan(
        SYMBOLS, _names(series), profile_key="custom",
        custom=CustomCriteria(price_above_ema50=True), today=TODAY,
    )
    assert result.profile_key == "custom"
    assert result.passed >= 1


def test_eligibility_overrides_are_applied():
    series = _world()
    strict = EligibilityConfig(min_avg_traded_value=10_000_000_000)
    result = _engine(series).scan(SYMBOLS, _names(series), eligibility=strict, today=TODAY)
    assert result.passed == 0
    assert any(r.code == "insufficient_traded_value" for r in result.rejections)


def test_config_is_echoed_for_reproducibility():
    series = _world()
    result = _engine(series).scan(SYMBOLS, _names(series), limit=7, today=TODAY)
    assert result.config["limit"] == 7
    assert result.config["profile"] == "momentum_breakout"
    assert "eligibility" in result.config


def test_two_identical_scans_produce_identical_output():
    series = _world()
    engine = _engine(series)
    a = engine.scan(SYMBOLS, _names(series), today=TODAY)
    b = engine.scan(SYMBOLS, _names(series), today=TODAY)
    assert [(c.symbol, c.score.total, c.rank) for c in a.candidates] == \
           [(c.symbol, c.score.total, c.rank) for c in b.candidates]
    assert [(r.symbol, r.code) for r in a.rejections] == [(r.symbol, r.code) for r in b.rejections]


def test_candidates_carry_their_criteria_outcomes():
    series = _world()
    result = _engine(series).scan(SYMBOLS, _names(series), profile_key="relative_strength", today=TODAY)
    assert result.candidates
    for candidate in result.candidates:
        assert candidate.criteria
        assert candidate.criteria_met >= 1
