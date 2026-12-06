"""Scan profiles and the deterministic ranking engine."""

import pytest

from app.scanner.custom import CustomCriteria, build_custom_profile
from app.scanner.metrics import compute_metrics
from app.scanner.profiles import PROFILES, get_profile, list_profiles
from app.scanner.ranking import SCORE_DISCLAIMER, score_candidate
from tests.fixtures.market import make_series, surging_volumes, trending

BENCH = {"1d": 0.1, "1w": 0.4, "1m": 1.5, "3m": 4.0}


def _m(closes, volumes=None):
    return compute_metrics(make_series("X.NS", closes, volumes=volumes), BENCH)


def test_every_profile_has_weights_summing_to_one():
    for profile in list_profiles():
        assert round(sum(profile.weights.values()), 6) == 1.0, profile.key


def test_every_profile_has_at_least_one_required_criterion():
    for profile in list_profiles():
        assert any(c.required for c in profile.criteria), profile.key


def test_every_profile_states_a_caveat():
    for profile in list_profiles():
        assert profile.caveat, profile.key


def test_unknown_profile_is_none():
    assert get_profile("does_not_exist") is None


def test_criteria_return_none_when_data_is_missing():
    thin = compute_metrics(make_series("T.NS", [100.0, 101.0]), None)
    results = PROFILES["momentum_breakout"].evaluate(thin)
    assert any(r.passed is None for r in results)


def test_a_rise_alone_is_not_a_breakout():
    """Steadily rising but with flat volume: the breakout profile must say no."""
    quiet_riser = _m(trending(n=300, drift=0.003))
    results = PROFILES["momentum_breakout"].evaluate(quiet_riser)
    volume = next(r for r in results if r.key == "volume_expansion")
    assert volume.passed is False


def test_volume_surge_is_detected():
    surging = _m(trending(n=300, drift=0.003), volumes=surging_volumes(300, 1_000_000, 3.0))
    results = PROFILES["volume_expansion"].evaluate(surging)
    assert next(r for r in results if r.key == "volume_surge").passed is True


def test_downtrend_fails_the_trend_profiles():
    falling = _m(trending(n=300, drift=-0.003))
    for key in ("momentum_breakout", "pullback", "low_risk"):
        results = PROFILES[key].evaluate(falling)
        assert any(r.passed is False for r in results if r.required), key


# --- ranking ----------------------------------------------------------------
def test_stronger_stock_scores_higher():
    weights = PROFILES["relative_strength"].weights
    strong = score_candidate(_m(trending(n=300, drift=0.004)), weights)
    weak = score_candidate(_m(trending(n=300, drift=-0.002)), weights)
    assert strong.total > weak.total


def test_score_is_bounded_and_explained():
    score = score_candidate(_m(trending(n=300, drift=0.003)), PROFILES["momentum_breakout"].weights)
    assert 0 <= score.total <= 100
    assert score.components
    assert score.positives or score.concerns
    assert score.disclaimer == SCORE_DISCLAIMER


def test_component_contributions_are_reported():
    score = score_candidate(_m(trending(n=300, drift=0.003)), PROFILES["momentum_breakout"].weights)
    scored = [c for c in score.components if c.value is not None]
    assert scored
    for component in scored:
        assert component.contribution == pytest.approx(component.value * component.weight * 100, abs=0.05)


def test_missing_components_reduce_coverage_not_score_to_zero():
    thin = compute_metrics(make_series("T.NS", trending(n=70, drift=0.003)), None)
    score = score_candidate(thin, PROFILES["momentum_breakout"].weights)
    assert score.total is not None
    assert score.coverage < 1.0 or score.data_quality < 1.0
    assert any("data-quality" in c or "components" in c for c in score.concerns)


def test_thin_data_is_penalised_against_an_identical_full_history():
    weights = PROFILES["relative_strength"].weights
    full = score_candidate(compute_metrics(make_series("F.NS", trending(n=300, drift=0.003)), BENCH), weights)
    thin = score_candidate(compute_metrics(make_series("T.NS", trending(n=70, drift=0.003)), BENCH), weights)
    assert thin.data_quality < full.data_quality


def test_no_data_scores_none_not_zero():
    score = score_candidate(compute_metrics(make_series("E.NS", []), None), PROFILES["low_risk"].weights)
    assert score.total is None
    assert score.concerns


def test_scoring_is_deterministic():
    m = _m(trending(n=300, drift=0.003))
    weights = PROFILES["pullback"].weights
    assert score_candidate(m, weights).total == score_candidate(m, weights).total


# --- custom profile ----------------------------------------------------------
def test_custom_profile_builds_only_requested_criteria():
    profile = build_custom_profile(CustomCriteria(rsi_min=40, atr_pct_max=5))
    assert {c.key for c in profile.criteria} == {"rsi_band", "atr_pct_max"}


def test_empty_custom_criteria_is_detected():
    assert CustomCriteria().is_empty() is True
    assert CustomCriteria(rsi_min=30).is_empty() is False


def test_custom_criteria_evaluate_against_real_metrics():
    profile = build_custom_profile(CustomCriteria(price_above_ema50=True))
    results = profile.evaluate(_m(trending(n=300, drift=0.003)))
    assert results[0].passed is True
