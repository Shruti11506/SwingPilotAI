"""Phase 6 section 3: signal fusion, agreement, conflict and veto rules.

The brief names three scenarios; they are the first three tests here. The rest
pin the methodology: weights sum to 100, a missing signal is dropped rather
than scored zero, confidence scales a contribution without flipping it, and a
conflict reduces the score instead of being averaged away.
"""

from app.decision.inputs import DecisionInputs, MarketContext
from app.decision.signals import (
    LABELS,
    WEIGHTS,
    direction_word,
    fuse_signals,
    volume_signal,
)
from tests.fixtures import decisions as D


def by_key(result):
    return {s.key: s for s in result.signals}


# --------------------------------------------------------------------------- #
# The brief's three scenarios
# --------------------------------------------------------------------------- #
def test_scenario_a_everything_agreeing_is_a_higher_quality_candidate():
    result = fuse_signals(D.scenario_a())
    assert result.score is not None and result.score > 20
    assert result.label in ("bullish", "strongly bullish")
    assert result.agreements, "an internally consistent chart should be reported as agreement"
    assert not result.rejecting_vetoes


def test_scenario_b_weak_volume_and_bad_fundamentals_reduce_the_score():
    strong = fuse_signals(D.scenario_a())
    weak = fuse_signals(D.scenario_b())
    assert weak.score is not None and strong.score is not None
    assert weak.score < strong.score
    keys = {c.key for c in weak.conflicts}
    assert "trend_vs_volume" in keys
    assert "chart_vs_fundamentals" in keys
    assert any(v.key == "breakout_without_volume" for v in weak.vetoes)


def test_scenario_c_a_strong_bear_regime_is_a_veto_not_a_headwind():
    result = fuse_signals(D.scenario_c())
    veto = next(v for v in result.vetoes if v.key == "strong_bear_regime")
    assert veto.effect == "reject", "a strong bear market must be able to stop a long, not just lower a score"
    assert any(c.key == "stock_vs_market" for c in result.conflicts)


# --------------------------------------------------------------------------- #
# Methodology
# --------------------------------------------------------------------------- #
def test_weights_sum_to_one_hundred_before_renormalisation():
    assert sum(WEIGHTS.values()) == 100.0


def test_every_weighted_signal_has_a_label():
    assert set(WEIGHTS) == set(LABELS)


def test_a_signal_that_cannot_be_read_is_dropped_not_scored_zero():
    inputs = D.inputs(market=D.unavailable_market())
    result = fuse_signals(inputs)
    market = by_key(result)["market"]
    assert market.available is False
    assert market.unavailable_reason
    assert "market" not in result.weights_used, "an unreadable signal must not carry weight"
    assert result.coverage < 1.0
    assert any("Market regime" in item for item in result.missing)


def test_the_remaining_weights_are_renormalised_to_one_hundred():
    result = fuse_signals(D.inputs(market=D.unavailable_market()))
    assert round(sum(result.weights_used.values()), 1) == 100.0


def test_nothing_readable_produces_no_score_rather_than_a_neutral_one():
    result = fuse_signals(D.scenario_no_data())
    assert result.score is None
    assert result.label == "unknown"
    assert "absence of data" in result.explanation
    assert len(result.missing) == len(WEIGHTS)


def test_confidence_scales_a_contribution_without_flipping_its_direction():
    clean = D.inputs()
    degraded = D.inputs(technical=D.thin_technical())
    clean_signal = by_key(fuse_signals(clean))["technical"]
    degraded_signal = by_key(fuse_signals(degraded))["technical"]
    if degraded_signal.available and clean_signal.available:
        assert degraded_signal.confidence <= clean_signal.confidence
        assert (degraded_signal.direction >= 0) == (clean_signal.direction >= 0)


def test_a_conflict_reduces_the_score_rather_than_being_averaged_away():
    result = fuse_signals(D.scenario_b())
    assert result.conflicts
    assert "conflict(s) reduced the score" in result.explanation


def test_the_explanation_refuses_to_call_the_score_a_probability():
    result = fuse_signals(D.scenario_a())
    assert "not a probability of profit" in result.explanation


def test_the_methodology_is_published_with_every_result():
    result = fuse_signals(D.scenario_a())
    assert "renormalised" in result.methodology
    assert "veto" in result.methodology


# --------------------------------------------------------------------------- #
# Individual readers
# --------------------------------------------------------------------------- #
def test_volume_reads_negative_when_volume_contradicts_the_move():
    signal = volume_signal(D.inputs(technical=D.weak_volume_technical()))
    assert signal.available
    assert signal.direction < 0
    assert "20-day average" in signal.detail


def test_volume_is_unavailable_when_the_provider_sent_none():
    technical = D.technical(D.breakout_series(320), volumes=[None] * 320)  # type: ignore[arg-type]
    signal = volume_signal(D.inputs(technical=technical))
    assert signal.available is False
    assert signal.unavailable_reason


def test_event_risk_only_ever_counts_against_an_entry():
    for days in (1, 5, 12, 40):
        result = fuse_signals(D.inputs(events=D.events(days)))
        signal = by_key(result)["event_risk"]
        assert signal.direction <= 0, "a corporate event cannot be a bullish signal"


def test_an_undated_calendar_is_not_treated_as_proof_there_is_no_event():
    signal = by_key(fuse_signals(D.inputs(events=D.events(None))))["event_risk"]
    assert signal.direction == 0.0
    assert "not proof" in signal.detail


def test_a_sector_that_cannot_be_matched_is_unavailable_not_neutral():
    inputs = D.inputs(market=D.bull_market(sector_rotation=None))
    signal = by_key(fuse_signals(inputs))["sector"]
    assert signal.available is False


def test_high_severity_red_flags_force_the_fundamental_signal_negative():
    signal = by_key(fuse_signals(D.inputs(fundamental=D.weak_fundamental())))["fundamental"]
    assert signal.available
    assert signal.direction < 0
    assert "red flag" in signal.detail


def test_direction_wording_matches_the_number():
    assert direction_word(0.9) == "strongly bullish"
    assert direction_word(0.3) == "bullish"
    assert direction_word(0.0) == "neutral"
    assert direction_word(-0.3) == "bearish"
    assert direction_word(-0.9) == "strongly bearish"


def test_fusing_an_empty_input_set_does_not_raise():
    result = fuse_signals(DecisionInputs(symbol="X", market=MarketContext()))
    assert result.score is None
