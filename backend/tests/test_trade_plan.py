"""Phase 6 sections 8 and 10: grounded reasoning and the assembled plan.

The plan is the artefact a reader acts on, so these tests check two things
above all: every field traces back to an engine, and nothing in it reads as an
instruction to trade or a promise of profit.
"""

from app.decision.classify import classify_setups
from app.decision.critic import challenge_trade
from app.decision.decision import make_decision
from app.decision.levels import generate_levels
from app.decision.opportunity import evaluate_opportunity
from app.decision.plan import NOTICE, build_trade_plan
from app.decision.reasoning import AI_RULES, deterministic_reasoning, grounding_context
from app.decision.safety import evaluate_safety
from app.decision.scenarios import generate_scenarios
from app.decision.signals import fuse_signals
from tests.fixtures import decisions as D

FORBIDDEN = (
    "buy now", "buy immediately", "sell now", "strong buy", "we recommend",
    "guaranteed", "will rise", "will fall", "risk-free", "sure thing",
)


def assemble(inputs, capital=5000.0):
    fusion = fuse_signals(inputs)
    classification = classify_setups(inputs)
    levels = generate_levels(inputs, classification.primary)
    safety = evaluate_safety(inputs, today=D.TODAY)
    opportunity = evaluate_opportunity(inputs, fusion, classification, safety)
    critic = challenge_trade(inputs, classification.primary, levels, safety)
    decision = make_decision(
        inputs, fusion, classification, levels, opportunity, critic, safety
    )
    reasoning = deterministic_reasoning(
        inputs, fusion, classification, levels, opportunity, critic, decision, safety
    )
    scenario = generate_scenarios(
        inputs.symbol, levels.risk_reward, capital, inputs.preferences.max_acceptable_loss
    )
    plan = build_trade_plan(
        inputs, fusion, classification, levels, opportunity, critic, decision, safety,
        reasoning, scenario, ai_status="AI interpretation is not active.",
    )
    return plan, (fusion, classification, levels, safety, opportunity, critic, decision)


# --------------------------------------------------------------------------- #
# Identity, decision and levels
# --------------------------------------------------------------------------- #
def test_the_plan_carries_identity_and_provenance():
    plan, _ = assemble(D.scenario_clean())
    assert plan.symbol == "TESTCO.NS"
    assert plan.name == "TestCo Industries"
    assert plan.exchange == "NSE"
    assert plan.as_of == D.TODAY.isoformat()
    assert plan.generated_at is not None


def test_every_decision_field_matches_the_decision_engine():
    plan, (_, _, _, _, opportunity, critic, decision) = assemble(D.scenario_clean())
    assert plan.decision == decision.decision
    assert plan.decision_definition == decision.definition
    assert plan.decision_rationale == decision.rationale
    assert plan.actionable_now == decision.actionable_now
    assert plan.opportunity_score == opportunity.score
    assert plan.critic_verdict == critic.verdict


def test_every_level_matches_the_level_engine():
    plan, (_, _, levels, _, _, _, _) = assemble(D.scenario_clean())
    assert plan.entry_zone_low == levels.entry_zone_low
    assert plan.stop_loss == levels.stop_loss
    assert plan.target1 == levels.target1
    assert plan.risk_reward == levels.risk_reward.risk_reward
    assert plan.risk_reward_worst_fill == levels.risk_reward.risk_reward_worst_fill


def test_the_plan_states_both_sides_of_the_case():
    plan, _ = assemble(D.scenario_clean())
    assert plan.bullish_evidence
    assert plan.why_worth_considering
    assert plan.counter_thesis
    assert plan.stop_rationale and plan.target_rationale


def test_a_rejected_candidate_still_produces_a_complete_plan():
    plan, _ = assemble(D.scenario_b())
    assert plan.decision == "REJECTED"
    assert plan.decision_rationale
    assert plan.counter_thesis
    assert plan.why_it_might_fail
    # No invented levels on a rejected plan.
    if plan.risk_reward is not None:
        assert plan.meets_risk_reward_threshold is not None


def test_a_plan_with_no_data_says_so_rather_than_showing_empty_levels():
    plan, _ = assemble(D.scenario_no_data())
    assert plan.decision == "NO_TRADE"
    assert plan.entry_zone_low is None
    assert plan.stop_loss is None
    assert plan.target1 is None
    assert plan.data_limitations
    assert plan.missing_information


def test_the_budget_block_is_attached_when_capital_is_supplied():
    plan, _ = assemble(D.scenario_clean(), capital=5000.0)
    assert plan.budget is not None
    assert plan.budget.feasible
    assert plan.budget.shares > 0
    assert plan.budget.outcomes


def test_without_capital_the_budget_explains_itself():
    plan, _ = assemble(D.scenario_clean(), capital=None)
    assert plan.budget is not None
    assert plan.budget.feasible is False
    assert any("do not depend on capital" in r for r in plan.budget.reasons_infeasible)


def test_no_field_in_the_plan_reads_as_an_instruction_to_trade():
    for fixture in ("scenario_clean", "scenario_a", "scenario_b", "scenario_c"):
        plan, _ = assemble(getattr(D, fixture)())
        blob = " ".join(
            [
                plan.decision_rationale, plan.entry_rationale, plan.entry_trigger or "",
                plan.stop_rationale, plan.target_rationale, plan.counter_thesis,
                plan.waiting_or_entering, plan.notice,
                " ".join(plan.why_worth_considering), " ".join(plan.why_it_might_fail),
                " ".join(plan.what_must_happen_next),
            ]
        ).lower()
        for phrase in FORBIDDEN:
            assert phrase not in blob, f"{fixture} contains '{phrase}'"


def test_the_notice_says_it_is_research_and_promises_nothing():
    plan, _ = assemble(D.scenario_clean())
    assert plan.notice == NOTICE
    lowered = NOTICE.lower()
    assert "no profit is promised" in lowered
    assert "not investment advice" in lowered
    assert "conditional" in lowered


# --------------------------------------------------------------------------- #
# Reasoning
# --------------------------------------------------------------------------- #
def test_the_deterministic_reasoning_answers_every_question_in_the_brief():
    inputs = D.scenario_clean()
    plan, (fusion, classification, levels, safety, opportunity, critic, decision) = assemble(inputs)
    reasoning = deterministic_reasoning(
        inputs, fusion, classification, levels, opportunity, critic, decision, safety
    )
    for key in (
        "why_interesting", "why_it_might_fail", "entry_challenge", "stop_reasoning",
        "target_reasoning", "what_must_happen_next", "news_relevance",
        "market_conditions", "waiting_or_entering",
    ):
        assert reasoning[key], f"{key} is empty"
    assert reasoning["generated_by"] == "deterministic engines"


def test_the_reasoning_challenges_the_entry_rather_than_selling_it():
    inputs = D.scenario_clean()
    _, (fusion, classification, levels, safety, opportunity, critic, decision) = assemble(inputs)
    reasoning = deterministic_reasoning(
        inputs, fusion, classification, levels, opportunity, critic, decision, safety
    )
    challenge = " ".join(reasoning["entry_challenge"]).lower()
    assert challenge
    assert "worst fill" in challenge or "confirm" in challenge


def test_the_grounding_brief_carries_only_measured_figures_and_its_rules():
    inputs = D.scenario_clean()
    _, (fusion, classification, levels, safety, opportunity, critic, decision) = assemble(inputs)
    context = grounding_context(
        inputs, fusion, classification, levels, opportunity, critic, decision
    )
    for heading in ("SYMBOL:", "PRICE:", "SIGNALS:", "FUSED:", "SETUP:", "LEVELS:",
                    "OPPORTUNITY:", "CRITIC:", "DECISION:"):
        assert heading in context
    assert AI_RULES in context


def test_the_ai_rules_forbid_inventing_anything_and_forbid_a_recommendation():
    lowered = AI_RULES.lower()
    for phrase in (
        "use only the measured figures", "do not add a price", "a stop", "a target",
        "risk/reward", "do not give a buy, sell or hold recommendation",
        "position size", "probability of profit",
    ):
        assert phrase in lowered
    assert "explain it rather than resolving it" in lowered


def test_the_grounding_brief_names_what_is_missing():
    inputs = D.inputs(fundamental=D.missing_fundamental(), news=D.missing_news())
    _, (fusion, classification, levels, safety, opportunity, critic, decision) = assemble(inputs)
    context = grounding_context(
        inputs, fusion, classification, levels, opportunity, critic, decision
    )
    assert "NOT MEASURED:" in context
