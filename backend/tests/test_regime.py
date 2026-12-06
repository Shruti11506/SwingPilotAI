"""Regime scoring: deterministic, weighted, and explicit about missing inputs."""

from app.core.market_config import REGIME_WEIGHTS
from app.analysis.regime import classify_regime


def test_weights_sum_to_one():
    assert round(sum(REGIME_WEIGHTS.values()), 6) == 1.0


def test_uniformly_bullish_inputs_give_a_bull_regime():
    result = classify_regime(0.9, 0.8, 0.7, 0.8, volatility_percentile=40)
    assert result.classification in ("bull", "strong_bull")
    assert result.posture in ("aggressive", "selective")


def test_uniformly_bearish_inputs_give_a_bear_regime():
    result = classify_regime(-0.9, -0.8, -0.7, -0.8, volatility_percentile=40)
    assert result.classification in ("bear", "strong_bear")
    assert result.posture == "defensive"


def test_flat_inputs_give_neutral():
    assert classify_regime(0.0, 0.0, 0.0, 0.0, 50).classification == "neutral"


def test_extreme_volatility_overrides_direction_without_implying_bearish():
    result = classify_regime(0.9, 0.8, 0.7, 0.8, volatility_percentile=95)
    assert result.classification == "high_volatility"
    assert result.volatility_override is True
    assert result.posture == "no_edge"
    # The directional score is preserved, not flipped negative.
    assert result.score > 0


def test_missing_components_reduce_confidence_rather_than_scoring_zero():
    partial = classify_regime(0.8, None, None, None, 40)
    assert partial.confidence < 1.0
    assert partial.score == 0.8
    assert any(not c.available for c in partial.components)


def test_no_inputs_is_unavailable():
    result = classify_regime(None, None, None, None)
    assert result.classification == "unavailable"
    assert result.score is None
    assert result.confidence == 0.0
    assert result.posture == "no_edge"


def test_identical_inputs_always_give_identical_output():
    a = classify_regime(0.3, 0.2, 0.1, 0.4, 55)
    b = classify_regime(0.3, 0.2, 0.1, 0.4, 55)
    assert (a.classification, a.score, a.posture) == (b.classification, b.score, b.posture)


def test_limitations_are_always_disclosed():
    assert classify_regime(0.5, 0.5, 0.5, 0.5, 40).limitations


def test_every_component_carries_its_weight():
    result = classify_regime(0.5, 0.5, 0.5, 0.5, 40)
    assert {c.key for c in result.components} == set(REGIME_WEIGHTS)
    for component in result.components:
        assert component.weight == REGIME_WEIGHTS[component.key]
