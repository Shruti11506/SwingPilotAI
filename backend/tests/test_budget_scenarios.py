"""Phase 6 sections 11 and 12: budget feasibility and P&L scenarios."""

from app.decision.riskreward import calculate_risk_reward
from app.decision.scenarios import (
    DEFAULT_CHARGES,
    SCENARIO_DISCLAIMER,
    estimate_charges,
    generate_scenarios,
)

RR = calculate_risk_reward(250.0, 250.0, 240.0, 270.0, 280.0)


def test_the_briefs_worked_example_exactly():
    # Capital 5,000; entry 250; stop 240; target 1 270; target 2 280.
    scenario = generate_scenarios("TESTCO.NS", RR, 5000.0)
    assert scenario.feasible
    assert scenario.shares == 20
    assert scenario.capital_used == 5000.0
    assert scenario.capital_unused == 0.0
    assert scenario.utilisation_pct == 100.0
    assert scenario.total_risk == 200.0
    assert scenario.total_risk_pct_of_capital == 4.0

    by_label = {o.label: o for o in scenario.outcomes}
    assert by_label["Stop reached"].gross_pnl == -200.0
    assert by_label["Target 1 reached"].gross_pnl == 400.0
    assert by_label["Target 2 reached"].gross_pnl == 600.0
    assert by_label["Target 1 reached"].gross_pct_on_capital_used == 8.0
    assert by_label["Target 2 reached"].gross_pct_on_total_capital == 12.0


def test_gross_charges_and_net_are_three_separate_figures():
    scenario = generate_scenarios("TESTCO.NS", RR, 5000.0)
    outcome = next(o for o in scenario.outcomes if o.label == "Target 1 reached")
    assert outcome.gross_pnl is not None
    assert outcome.estimated_charges is not None and outcome.estimated_charges > 0
    assert outcome.estimated_net_pnl == round(outcome.gross_pnl - outcome.estimated_charges, 2)
    assert outcome.estimated_net_pnl < outcome.gross_pnl


def test_every_outcome_names_its_assumption():
    for outcome in generate_scenarios("TESTCO.NS", RR, 5000.0).outcomes:
        assert outcome.assumption
    assert "not a forecast" in SCENARIO_DISCLAIMER.lower()


def test_a_gap_through_the_stop_is_acknowledged():
    outcome = next(
        o for o in generate_scenarios("TESTCO.NS", RR, 5000.0).outcomes
        if o.label == "Stop reached"
    )
    assert "gap" in outcome.assumption


def test_capital_is_left_unused_rather_than_forced_into_the_trade():
    scenario = generate_scenarios("TESTCO.NS", RR, 5600.0)
    assert scenario.shares == 22
    assert scenario.capital_unused == 100.0
    assert scenario.utilisation_pct is not None and scenario.utilisation_pct < 100.0


def test_leftover_capital_is_explained_rather_than_spent():
    # A whole-number share count always leaves a remainder smaller than one
    # share; the engine says so instead of rounding up to use the budget.
    scenario = generate_scenarios("TESTCO.NS", RR, 5249.0)
    assert scenario.shares == 20
    assert scenario.capital_unused == 249.0
    assert any("not raised to consume the budget" in note for note in scenario.notes)
    assert any("Phase 7" in note for note in scenario.notes)


def test_a_remainder_too_small_to_mention_produces_no_note():
    scenario = generate_scenarios("TESTCO.NS", RR, 5000.0)
    assert scenario.capital_unused == 0.0
    assert not any("left unused" in note for note in scenario.notes)


def test_a_share_price_above_the_budget_is_reported_as_a_fact_not_a_verdict():
    expensive = calculate_risk_reward(6000.0, 6000.0, 5700.0, 6600.0)
    scenario = generate_scenarios("TESTCO.NS", expensive, 5000.0)
    assert scenario.feasible is False
    assert scenario.shares == 0
    assert any("not a judgement on the stock" in r for r in scenario.reasons_infeasible)


def test_no_capital_means_no_feasibility_but_the_levels_still_stand():
    scenario = generate_scenarios("TESTCO.NS", RR, None)
    assert scenario.feasible is False
    assert any("do not depend on capital" in r for r in scenario.reasons_infeasible)


def test_invalid_levels_cannot_be_sized():
    broken = calculate_risk_reward(250.0, 250.0, 260.0, 270.0)
    scenario = generate_scenarios("TESTCO.NS", broken, 5000.0)
    assert scenario.feasible is False
    assert "nothing to size" in scenario.reasons_infeasible[0]


def test_no_risk_reward_at_all_is_handled():
    scenario = generate_scenarios("TESTCO.NS", None, 5000.0)
    assert scenario.feasible is False
    assert scenario.reasons_infeasible


def test_a_maximum_acceptable_loss_is_checked_not_enforced_by_resizing():
    inside = generate_scenarios("TESTCO.NS", RR, 5000.0, max_acceptable_loss=500.0)
    outside = generate_scenarios("TESTCO.NS", RR, 5000.0, max_acceptable_loss=100.0)
    assert inside.within_max_loss is True
    assert outside.within_max_loss is False
    assert outside.shares == 20, "sizing to a risk budget is Phase 7, not this engine"
    assert any("Phase 7" in note for note in outside.notes)


def test_charges_are_labelled_as_estimates_with_their_rates_attached():
    charges = estimate_charges(5000.0, 5400.0)
    assert charges.estimated is True
    assert charges.rates_used == DEFAULT_CHARGES
    assert "ESTIMATES" in charges.note
    assert charges.total == round(
        charges.brokerage + charges.stt + charges.exchange + charges.sebi
        + charges.stamp_duty + charges.gst + charges.dp_charges + charges.slippage,
        2,
    )


def test_statutory_components_are_itemised():
    charges = estimate_charges(5000.0, 5400.0)
    assert charges.stt > 0
    assert charges.stamp_duty > 0
    assert charges.exchange > 0
    assert charges.sebi > 0
    assert charges.dp_charges > 0
    assert charges.slippage > 0


def test_slippage_is_separate_and_can_be_set_to_zero():
    with_slippage = estimate_charges(5000.0, 5400.0, slippage_pct=0.05)
    without = estimate_charges(5000.0, 5400.0, slippage_pct=0.0)
    assert without.slippage == 0.0
    assert with_slippage.total > without.total


def test_a_broker_rate_can_be_supplied_and_is_capped_per_side():
    charges = estimate_charges(
        100000.0, 100000.0, rates={"brokerage_pct": 0.03, "brokerage_cap": 20.0}
    )
    assert charges.brokerage == 40.0  # capped at 20 a side


def test_a_sell_only_estimate_has_no_dp_charge_when_nothing_is_sold():
    charges = estimate_charges(5000.0, 0.0)
    assert charges.dp_charges == 0.0


def test_the_scenario_never_promises_profit():
    scenario = generate_scenarios("TESTCO.NS", RR, 5000.0)
    text = (scenario.disclaimer + " " + scenario.summary).lower()
    assert "no profit is promised" in scenario.disclaimer.lower()
    for phrase in ("will reach", "guaranteed", "expected profit"):
        assert phrase not in text
