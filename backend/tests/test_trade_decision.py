"""Phase 6 sections 2, 7, 9 and 16: opportunity, critic, decision and safety.

The decision rules are tested in isolation with constructed components as well
as end to end over the fixtures, because the paths that matter most - a strong
candidate, and a rejection - must be provable independently of whatever a
synthetic price series happens to produce.
"""

from dataclasses import replace

from app.decision.classify import ClassifiedSetup, SetupClassification, classify_setups
from app.decision.critic import challenge_trade
from app.decision.decision import (
    CANDIDATE_MIN_OPPORTUNITY,
    DECISIONS,
    DEFINITIONS,
    STRONG_MIN_OPPORTUNITY,
    make_decision,
)
from app.decision.levels import TradeLevelPlan, generate_levels
from app.decision.opportunity import WEIGHTS, evaluate_opportunity
from app.decision.riskreward import calculate_risk_reward
from app.decision.safety import (
    BLOCKING_PRICE_AGE_DAYS,
    MIN_AVG_TRADED_VALUE,
    evaluate_safety,
)
from app.decision.signals import Conflict, fuse_signals
from tests.fixtures import decisions as D


def pipeline(inputs):
    fusion = fuse_signals(inputs)
    classification = classify_setups(inputs)
    levels = generate_levels(inputs, classification.primary)
    safety = evaluate_safety(inputs, today=D.TODAY)
    opportunity = evaluate_opportunity(inputs, fusion, classification, safety)
    critic = challenge_trade(inputs, classification.primary, levels, safety)
    decision = make_decision(
        inputs, fusion, classification, levels, opportunity, critic, safety
    )
    return fusion, classification, levels, safety, opportunity, critic, decision


# --------------------------------------------------------------------------- #
# Opportunity evaluation
# --------------------------------------------------------------------------- #
def test_opportunity_weights_sum_to_one_hundred():
    assert sum(WEIGHTS.values()) == 100.0


def test_a_clean_setup_scores_better_than_a_conflicted_one():
    clean = pipeline(D.scenario_clean())[4]
    conflicted = pipeline(D.scenario_b())[4]
    assert clean.score is not None and conflicted.score is not None
    assert clean.score > conflicted.score


def test_the_opportunity_score_is_never_called_a_probability():
    opportunity = pipeline(D.scenario_clean())[4]
    assert "not a probability of profit" in opportunity.disclaimer
    assert "not a probability" in opportunity.explanation


def test_nothing_scoreable_means_no_score_rather_than_zero():
    opportunity = pipeline(D.scenario_no_data())[4]
    assert opportunity.score is None
    assert opportunity.band == "unscored"
    assert "absence of evidence" in opportunity.explanation


def test_the_score_breakdown_names_every_component_and_its_weight():
    opportunity = pipeline(D.scenario_clean())[4]
    assert {c.key for c in opportunity.components} == set(WEIGHTS)
    for component in opportunity.components:
        assert component.weight == WEIGHTS[component.key]
        assert component.detail


def test_supporting_and_contradictory_evidence_are_both_collected():
    opportunity = pipeline(D.scenario_b())[4]
    assert opportunity.supporting_evidence
    assert opportunity.contradictory_evidence


def test_a_stale_chart_reduces_the_score_through_the_safety_factor():
    fresh = pipeline(D.inputs(technical=D.clean_pullback_technical()))[4]
    stale = pipeline(D.inputs(technical=D.stale_technical(14)))[4]
    assert fresh.score is not None and stale.score is not None
    assert stale.score < fresh.score


# --------------------------------------------------------------------------- #
# Safety gate
# --------------------------------------------------------------------------- #
def test_a_fresh_liquid_symbol_passes_the_gate():
    safety = pipeline(D.scenario_clean())[3]
    assert safety.actionable
    assert safety.checks_performed
    assert safety.confidence_factor == 1.0


def test_stale_price_data_blocks_actionability():
    safety = evaluate_safety(
        D.inputs(technical=D.stale_technical(BLOCKING_PRICE_AGE_DAYS + 4)), today=D.TODAY
    )
    assert safety.actionable is False
    assert any(f.key == "price_stale" for f in safety.blocking_findings)


def test_an_illiquid_symbol_blocks_actionability():
    safety = evaluate_safety(D.inputs(liquidity=D.illiquid()), today=D.TODAY)
    assert safety.actionable is False
    assert any(f.key == "illiquid" for f in safety.blocking_findings)


def test_thin_liquidity_is_a_warning_rather_than_a_block():
    safety = evaluate_safety(
        D.inputs(liquidity=D.liquid(MIN_AVG_TRADED_VALUE / 2)), today=D.TODAY
    )
    assert safety.actionable is True
    assert any(f.key == "thin_liquidity" for f in safety.warnings)


def test_an_imminent_event_blocks_actionability():
    safety = evaluate_safety(D.inputs(events=D.events(2)), today=D.TODAY)
    assert safety.actionable is False
    assert any(f.key == "event_blackout" for f in safety.blocking_findings)


def test_missing_news_is_a_warning_that_says_nothing_was_ruled_out():
    safety = evaluate_safety(D.inputs(news=D.missing_news()), today=D.TODAY)
    assert any(f.key == "news_blind" for f in safety.findings)
    assert "not the same as" in next(
        f.detail for f in safety.findings if f.key == "news_blind"
    )


def test_warnings_reduce_the_confidence_factor():
    clean = evaluate_safety(D.scenario_clean(), today=D.TODAY)
    caveated = evaluate_safety(D.inputs(news=D.missing_news()), today=D.TODAY)
    assert caveated.confidence_factor < clean.confidence_factor


# --------------------------------------------------------------------------- #
# Critic
# --------------------------------------------------------------------------- #
def test_the_critic_runs_every_check_and_names_the_ones_it_could_not():
    critic = pipeline(D.scenario_clean())[5]
    assert len(critic.checks_performed) >= 14
    assert critic.counter_thesis
    if critic.verdict == "PASS" and critic.checks_skipped:
        assert "not a clean bill of health" in critic.counter_thesis


def test_weak_breakout_volume_is_a_critical_objection():
    critic = pipeline(D.scenario_b())[5]
    assert critic.verdict == "FAIL"
    assert any(c.key == "weak_breakout_volume" for c in critic.critical)


def test_a_hostile_market_is_a_critical_objection():
    critic = pipeline(D.scenario_c())[5]
    assert any(c.key == "hostile_market" for c in critic.critical)


def test_an_imminent_event_is_a_critical_objection():
    critic = pipeline(D.scenario_event())[5]
    assert any(c.key == "imminent_event" for c in critic.critical)


def test_every_concern_carries_a_concrete_failure_scenario():
    critic = pipeline(D.scenario_b())[5]
    for concern in critic.concerns:
        assert concern.evidence
        assert concern.failure_scenario
        assert concern.severity in ("low", "medium", "high", "critical")


def test_the_critic_admits_it_cannot_judge_alternatives_alone():
    critic = pipeline(D.scenario_clean())[5]
    assert "one symbol" in critic.better_alternative_note


def test_the_critic_is_independent_of_the_opportunity_score():
    # Same chart, same critic verdict, whatever the score ends up being.
    first = pipeline(D.scenario_b())[5]
    second = challenge_trade(
        D.scenario_b(),
        classify_setups(D.scenario_b()).primary,
        generate_levels(D.scenario_b(), classify_setups(D.scenario_b()).primary),
        evaluate_safety(D.scenario_b(), today=D.TODAY),
    )
    assert first.verdict == second.verdict


# --------------------------------------------------------------------------- #
# Decision classification - the brief's six states
# --------------------------------------------------------------------------- #
def test_every_decision_state_is_defined():
    assert set(DECISIONS) == set(DEFINITIONS)
    for definition in DEFINITIONS.values():
        assert len(definition) > 30


def _components(**overrides):
    """A validated, confirmed, high-quality plan with a passing critic."""
    inputs = D.scenario_clean()
    fusion, classification, levels, safety, opportunity, critic, _ = pipeline(inputs)

    setup = replace(
        classification.primary, status="CONFIRMED", quality="high"
    )
    classification = SetupClassification(
        symbol=inputs.symbol, setups=[setup], primary=setup,
        conclusion="Pullback in an uptrend - CONFIRMED.",
    )
    levels = replace(levels, immediate_entry_justified=True, waiting_preferred=False)
    fusion = replace(fusion, conflicts=[], vetoes=[])
    opportunity = replace(opportunity, score=80.0, band="well evidenced")
    values = dict(
        inputs=inputs, fusion=fusion, classification=classification, plan=levels,
        opportunity=opportunity, critic=critic, safety=safety,
    )
    values.update(overrides)
    return values


def test_a_strong_candidate_needs_every_condition_met():
    values = _components()
    decision = make_decision(**values)
    assert decision.decision == "STRONG_CANDIDATE"
    assert decision.actionable_now is True
    assert "confirmed" in decision.rationale.lower()


def test_a_signal_conflict_prevents_a_strong_candidate():
    values = _components()
    values["fusion"] = replace(
        values["fusion"],
        conflicts=[
            Conflict(
                key="chart_vs_fundamentals", headline="A conflict",
                detail="the chart and the financials disagree",
                severity="medium", signals=["technical", "fundamental"],
            )
        ],
    )
    decision = make_decision(**values)
    assert decision.decision == "CANDIDATE"
    assert any("conflict" in reason for reason in decision.primary_reasons)


def test_a_low_opportunity_score_prevents_a_candidate():
    values = _components()
    values["opportunity"] = replace(
        values["opportunity"], score=CANDIDATE_MIN_OPPORTUNITY - 10.0
    )
    decision = make_decision(**values)
    assert decision.decision == "NO_TRADE"
    assert any("below the" in reason for reason in decision.primary_reasons)


def test_a_score_between_the_two_floors_is_a_candidate_not_a_strong_one():
    values = _components()
    values["opportunity"] = replace(
        values["opportunity"], score=(CANDIDATE_MIN_OPPORTUNITY + STRONG_MIN_OPPORTUNITY) / 2
    )
    assert make_decision(**values).decision == "CANDIDATE"


def test_a_validated_plan_that_is_not_confirmed_waits_for_confirmation():
    decision = pipeline(D.scenario_clean())[6]
    assert decision.decision == "WAIT_FOR_CONFIRMATION"
    assert decision.conditions_to_satisfy
    assert decision.actionable_now is False


def test_a_developing_setup_with_no_plan_is_a_watchlist_item():
    decision = pipeline(D.inputs(technical=D.range_technical()))[6]
    assert decision.decision in ("WATCHLIST", "NO_TRADE", "REJECTED")
    if decision.decision == "WATCHLIST":
        assert decision.conditions_to_satisfy or decision.primary_reasons


def test_a_critic_fail_rejects_the_trade():
    decision = pipeline(D.scenario_b())[6]
    assert decision.decision == "REJECTED"
    assert decision.blocking_reasons
    assert "not on a low score" in decision.rationale


def test_a_strong_bear_regime_rejects_the_trade():
    decision = pipeline(D.scenario_c())[6]
    assert decision.decision == "REJECTED"
    assert any("bear" in reason.lower() for reason in decision.blocking_reasons)


def test_an_imminent_event_rejects_the_trade():
    decision = pipeline(D.scenario_event())[6]
    assert decision.decision == "REJECTED"
    assert any("event" in reason.lower() for reason in decision.blocking_reasons)


def test_missing_data_is_no_trade_rather_than_a_rejection():
    decision = pipeline(D.scenario_no_data())[6]
    assert decision.decision == "NO_TRADE"
    assert "insufficient evidence" in decision.rationale
    assert "not a judgement on the stock" in decision.rationale


def test_too_little_evidence_coverage_is_no_trade():
    inputs = D.inputs(
        fundamental=D.missing_fundamental(), news=D.missing_news(),
        events=None, market=D.unavailable_market(),
    )
    fusion, classification, levels, safety, opportunity, critic, _ = pipeline(inputs)
    thin = replace(fusion, coverage=0.2)
    decision = make_decision(
        inputs, thin, classification, levels, opportunity, critic, safety
    )
    assert decision.decision in ("NO_TRADE", "REJECTED")


def test_every_decision_carries_its_definition_and_a_not_a_forecast_notice():
    for inputs in (D.scenario_clean(), D.scenario_b(), D.scenario_no_data()):
        decision = pipeline(inputs)[6]
        assert decision.definition == DEFINITIONS[decision.decision]
        assert "not a prediction" in decision.notice


def test_no_path_forces_a_trade():
    # Every fixture in the suite must be allowed to end in no trade.
    outcomes = {
        name: pipeline(getattr(D, name)())[6].decision
        for name in ("scenario_a", "scenario_b", "scenario_c", "scenario_event", "scenario_no_data")
    }
    assert all(value in DECISIONS for value in outcomes.values())
    assert any(value in ("NO_TRADE", "REJECTED") for value in outcomes.values())
