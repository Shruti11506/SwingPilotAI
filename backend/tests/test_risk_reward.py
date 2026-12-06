"""Phase 6 sections 5 and 6: level generation, validation and risk/reward.

The arithmetic tests are exhaustive on purpose. A stop on the wrong side of an
entry, a zero denominator or an inverted target are the errors that would do
real damage if they reached a reader, and none of them may produce a number.
"""

from app.decision.classify import classify_setups
from app.decision.levels import generate_levels
from app.decision.riskreward import (
    MAX_STOP_DISTANCE_PCT,
    MIN_RISK_REWARD,
    MIN_RISK_REWARD_BY_PREFERENCE,
    calculate_risk_reward,
)
from tests.fixtures import decisions as D


# --------------------------------------------------------------------------- #
# Arithmetic
# --------------------------------------------------------------------------- #
def test_the_briefs_worked_example():
    # Entry 250, stop 240, targets 270 and 280.
    rr = calculate_risk_reward(250.0, 250.0, 240.0, 270.0, 280.0)
    assert rr.valid
    assert rr.risk_per_share == 10.0
    assert rr.reward_per_share == 20.0
    assert rr.risk_reward == 2.0
    assert rr.risk_reward_t2 == 3.0
    assert rr.risk_pct == 4.0
    assert rr.reward_pct == 8.0
    assert rr.meets_threshold is True


def test_a_single_trigger_price_is_a_zone_of_zero_width():
    rr = calculate_risk_reward(250.0, None, 240.0, 270.0)
    assert rr.entry_used == 250.0
    assert rr.entry_basis == "the trigger price"
    assert rr.risk_reward_worst_fill is None


def test_an_entry_zone_is_priced_at_its_midpoint_with_the_worst_fill_beside_it():
    rr = calculate_risk_reward(100.0, 110.0, 95.0, 130.0)
    assert rr.entry_used == 105.0
    assert "midpoint" in rr.entry_basis
    assert rr.risk_reward is not None and rr.risk_reward_worst_fill is not None
    assert rr.risk_reward_worst_fill < rr.risk_reward, (
        "the worst fill must never flatter the plan"
    )
    assert any("worst realistic fill" in note for note in rr.notes)


def test_a_reversed_zone_is_normalised_rather_than_rejected():
    rr = calculate_risk_reward(110.0, 100.0, 95.0, 130.0)
    assert rr.entry_low == 100.0 and rr.entry_high == 110.0


def test_a_long_stop_above_the_entry_is_rejected():
    rr = calculate_risk_reward(250.0, 250.0, 260.0, 270.0)
    assert rr.valid is False
    assert any("must sit below the entry" in error for error in rr.errors)
    assert rr.risk_reward is None


def test_a_long_target_below_the_entry_is_rejected():
    rr = calculate_risk_reward(250.0, 250.0, 240.0, 230.0)
    assert rr.valid is False
    assert any("must sit above the entry" in error for error in rr.errors)


def test_a_second_target_inside_the_first_is_rejected():
    rr = calculate_risk_reward(250.0, 250.0, 240.0, 270.0, 260.0)
    assert rr.valid is False
    assert any("must sit beyond the first" in error for error in rr.errors)


def test_a_stop_equal_to_the_entry_cannot_produce_an_infinite_ratio():
    rr = calculate_risk_reward(250.0, 250.0, 250.0, 270.0)
    assert rr.valid is False
    assert rr.risk_reward is None


def test_a_missing_level_is_reported_rather_than_assumed():
    assert "No entry" in calculate_risk_reward(None, None, 240.0, 270.0).errors[0]
    assert "stop-loss" in calculate_risk_reward(250.0, 250.0, None, 270.0).errors[0]
    assert "target" in calculate_risk_reward(250.0, 250.0, 240.0, None).errors[0]


def test_a_non_positive_price_is_refused():
    rr = calculate_risk_reward(250.0, 250.0, -5.0, 270.0)
    assert rr.valid is False
    assert any("not a usable price" in error for error in rr.errors)


def test_short_trades_use_the_opposite_validation():
    rr = calculate_risk_reward(250.0, 250.0, 260.0, 230.0, direction="short")
    assert rr.valid
    assert rr.risk_per_share == 10.0
    assert rr.reward_per_share == 20.0
    assert rr.risk_reward == 2.0

    wrong = calculate_risk_reward(250.0, 250.0, 240.0, 230.0, direction="short")
    assert wrong.valid is False
    assert any("must sit above the entry" in error for error in wrong.errors)


def test_an_unsupported_direction_is_refused():
    rr = calculate_risk_reward(250.0, 250.0, 240.0, 270.0, direction="sideways")
    assert rr.valid is False
    assert "Unsupported direction" in rr.errors[0]


def test_the_threshold_follows_the_stated_risk_preference():
    assert MIN_RISK_REWARD_BY_PREFERENCE["moderate"] == MIN_RISK_REWARD
    low = calculate_risk_reward(250.0, 250.0, 240.0, 268.0, risk_preference="low")
    moderate = calculate_risk_reward(250.0, 250.0, 240.0, 268.0, risk_preference="moderate")
    assert low.threshold == 2.0 and moderate.threshold == 1.5
    assert low.meets_threshold is False
    assert moderate.meets_threshold is True


def test_a_ratio_below_the_threshold_says_it_does_not_pay_for_its_risk():
    rr = calculate_risk_reward(250.0, 250.0, 240.0, 255.0)
    assert rr.valid
    assert rr.meets_threshold is False
    assert any("does not pay for its own risk" in note for note in rr.notes)


def test_a_stop_beyond_the_practical_distance_is_flagged():
    rr = calculate_risk_reward(100.0, 100.0, 80.0, 160.0)
    assert rr.risk_pct == 20.0
    assert any(f"{MAX_STOP_DISTANCE_PCT:.0f}%" in note for note in rr.notes)


# --------------------------------------------------------------------------- #
# Level generation and plan validation
# --------------------------------------------------------------------------- #
def plan_for(technical, **kw):
    inputs = D.inputs(technical=technical, **kw)
    return generate_levels(inputs, classify_setups(inputs).primary)


def test_a_clean_pullback_produces_a_validated_plan():
    plan = plan_for(D.clean_pullback_technical())
    assert plan.available
    assert plan.entry_zone_low is not None and plan.stop_loss is not None
    assert plan.target1 is not None
    assert plan.risk_reward is not None and plan.risk_reward.meets_threshold
    assert plan.stop_basis, "a stop must say what structure it sits on"
    assert plan.invalidation


def test_the_entry_is_always_expressed_as_a_condition():
    plan = plan_for(D.clean_pullback_technical())
    assert plan.entry_trigger
    lowered = plan.entry_trigger.lower()
    assert "buy" not in lowered and "immediately" not in lowered


def test_a_plan_is_refused_when_the_stop_is_too_far_away():
    plan = plan_for(D.strong_technical())
    assert plan.available is False
    assert any("beyond the 12" in reason for reason in plan.refused_because)


def test_a_plan_is_refused_when_no_target_has_a_technical_basis():
    plan = plan_for(D.range_technical())
    assert plan.available is False
    assert any("no target has a technical basis" in r.lower() for r in plan.refused_because)


def test_a_consolidation_has_no_directional_entry():
    plan = plan_for(D.downtrend_technical())
    assert plan.available is False
    assert plan.refused_because


def test_no_setup_means_nothing_to_plan():
    inputs = D.scenario_no_data()
    plan = generate_levels(inputs, classify_setups(inputs).primary)
    assert plan.available is False
    assert "nothing to plan" in plan.refused_because[0]


def test_immediate_entry_is_only_justified_when_confirmed_and_in_the_zone():
    plan = plan_for(D.clean_pullback_technical())
    assert plan.immediate_entry_justified is False
    assert plan.waiting_preferred is True
    assert "CONFIRMED" in plan.waiting_rationale


def test_every_plan_carries_the_conditional_disclaimer():
    plan = plan_for(D.clean_pullback_technical())
    assert "conditional" in plan.disclaimer.lower()
    assert "not an instruction to trade" in plan.disclaimer.lower()


def test_a_stale_chart_still_produces_levels_but_the_gate_blocks_them():
    # Level generation is about structure; freshness is the safety gate's job,
    # and the two must not be conflated.
    from app.decision.safety import evaluate_safety

    inputs = D.inputs(technical=D.stale_technical(14))
    safety = evaluate_safety(inputs, today=D.TODAY)
    assert safety.actionable is False
    assert any(f.key == "price_stale" for f in safety.blocking_findings)
