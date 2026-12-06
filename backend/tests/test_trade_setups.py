"""Phase 6 section 4: setup classification and lifecycle status."""

from app.decision.classify import (
    ACTIONABLE_STATUSES,
    DEAD_STATUSES,
    PHASE4_KEYS,
    STATUSES,
    STATUS_MEANING,
    _map_phase4_status,
    classify_setups,
)
from tests.fixtures import decisions as D


def keys(classification):
    return {s.key for s in classification.setups}


# --------------------------------------------------------------------------- #
# Vocabulary
# --------------------------------------------------------------------------- #
def test_every_status_the_brief_lists_is_supported():
    for status in (
        "FORMING", "DEVELOPING", "APPROACHING_TRIGGER", "TRIGGERED",
        "CONFIRMED", "FAILED", "INVALIDATED", "EXPIRED",
    ):
        assert status in STATUSES
        assert STATUS_MEANING[status]


def test_only_triggered_and_confirmed_can_be_actionable():
    assert set(ACTIONABLE_STATUSES) == {"TRIGGERED", "CONFIRMED"}


def test_the_dead_statuses_are_the_three_terminal_ones():
    assert set(DEAD_STATUSES) == {"FAILED", "INVALIDATED", "EXPIRED"}


# --------------------------------------------------------------------------- #
# Mapping Phase 4's statuses onto the lifecycle
# --------------------------------------------------------------------------- #
def test_phase4_statuses_map_onto_the_lifecycle():
    assert _map_phase4_status("breakout", "confirmed", 2.0)[0] == "CONFIRMED"
    assert _map_phase4_status("breakout", "approaching", 1.0)[0] == "APPROACHING_TRIGGER"
    assert _map_phase4_status("breakout", "extended", 2.0)[0] == "EXPIRED"
    assert _map_phase4_status("pullback", "potential_entry", None)[0] == "TRIGGERED"
    assert _map_phase4_status("pullback", "trend_damaged", None)[0] == "INVALIDATED"
    assert _map_phase4_status("continuation", "deteriorating", None)[0] == "FAILED"


def test_a_setup_phase4_did_not_find_is_skipped_not_invented():
    assert _map_phase4_status("breakout", "no_setup", 2.0) is None
    assert _map_phase4_status("breakout", "healthy_trend", 2.0) is None


def test_a_confirmed_breakout_on_weak_volume_is_downgraded_to_triggered():
    # The pattern detector may call it confirmed; a break the market did not
    # participate in is not a confirmed break.
    status, quality = _map_phase4_status("breakout", "confirmed", 0.6)
    assert status == "TRIGGERED"
    assert quality == "low"


def test_every_phase4_setup_key_is_mapped():
    assert set(PHASE4_KEYS) == {"breakout", "pullback", "continuation", "consolidation"}


# --------------------------------------------------------------------------- #
# Classification over real engine output
# --------------------------------------------------------------------------- #
def test_a_breakout_chart_produces_a_breakout_setup():
    classification = classify_setups(D.scenario_a())
    assert "breakout" in keys(classification)
    assert classification.primary is not None


def test_a_pullback_chart_produces_a_pullback_setup():
    classification = classify_setups(D.inputs(technical=D.pullback_technical()))
    assert "pullback_uptrend" in keys(classification)


def test_no_setup_is_listed_twice_however_many_engines_find_it():
    classification = classify_setups(D.inputs(technical=D.pullback_technical()))
    found = [s.key for s in classification.setups]
    assert len(found) == len(set(found))


def test_a_long_range_setup_is_not_offered_in_a_downtrend():
    classification = classify_setups(D.inputs(technical=D.downtrend_technical()))
    assert "range_breakout" not in keys(classification)


def test_degraded_history_suppresses_every_setup():
    classification = classify_setups(D.inputs(technical=D.thin_technical()))
    assert classification.setups == []
    assert classification.reasons_none
    assert any("degraded" in reason for reason in classification.reasons_none)


def test_no_technical_analysis_means_no_classification():
    classification = classify_setups(D.scenario_no_data())
    assert classification.setups == []
    assert classification.unavailable_reason
    assert "NO SETUP IDENTIFIED" in classification.conclusion


def test_every_setup_carries_its_meaning_trigger_and_invalidation():
    classification = classify_setups(D.inputs(technical=D.pullback_technical()))
    for setup in classification.setups:
        assert setup.status_meaning == STATUS_MEANING[setup.status]
        assert setup.description
        assert setup.quality in ("high", "moderate", "low")
        if setup.status in ACTIONABLE_STATUSES:
            assert setup.invalidation, f"{setup.key} is actionable without an invalidation level"


def test_the_primary_setup_is_the_furthest_along():
    classification = classify_setups(D.inputs(technical=D.pullback_technical()))
    primary = classification.primary
    assert primary is not None
    order = {s: i for i, s in enumerate(
        ("FORMING", "DEVELOPING", "APPROACHING_TRIGGER", "TRIGGERED", "CONFIRMED")
    )}
    for setup in classification.setups:
        if not setup.dead:
            assert order[primary.status] >= order[setup.status]


def test_a_dead_setup_is_never_actionable():
    classification = classify_setups(D.inputs(technical=D.pullback_technical()))
    for setup in classification.setups:
        if setup.dead:
            assert setup.actionable is False


def test_a_low_quality_setup_is_not_actionable_even_when_triggered():
    classification = classify_setups(D.scenario_b())
    for setup in classification.setups:
        if setup.quality == "low":
            assert setup.actionable is False
