"""Grounded trade reasoning (section 8).

The division of labour is the same one Phase 5 established and it is enforced
in code, not requested in a prompt: deterministic engines produce every number,
every level and every verdict; the reasoning layer only puts them into prose.

So this module does two things. It writes a deterministic explanation from the
structured results, which is what the API returns by default and what ships
when no model is configured. And it builds the measured-figures brief that is
handed to a model when the operator has enabled one, listing only figures that
were actually computed.

Nothing here invents a price, an indicator, a news item or a level. If a figure
is missing it is named as missing.
"""

from typing import List, Optional

from app.decision.classify import ClassifiedSetup, SetupClassification
from app.decision.critic import CriticReport
from app.decision.decision import TradeDecision
from app.decision.inputs import DecisionInputs
from app.decision.levels import TradeLevelPlan
from app.decision.opportunity import OpportunityEvaluation
from app.decision.safety import SafetyReport
from app.decision.scenarios import BudgetScenario
from app.decision.signals import FusionResult

AI_RULES = (
    "Use ONLY the measured figures below. Do not add a price, an indicator, a news item, a "
    "corporate event, a support or resistance level, an entry, a stop, a target or a "
    "risk/reward figure that is not in the input, even if you believe you know it. Do not "
    "give a buy, sell or hold recommendation, a price target of your own, a position size or "
    "a probability of profit. Where the input reports a conflict, explain it rather than "
    "resolving it. Where a figure is missing, say it is not available."
)


def _line(label: str, value: object) -> Optional[str]:
    return None if value in (None, "", [], {}) else f"{label}: {value}"


def grounding_context(
    inputs: DecisionInputs,
    fusion: FusionResult,
    classification: SetupClassification,
    plan: Optional[TradeLevelPlan],
    opportunity: OpportunityEvaluation,
    critic: CriticReport,
    decision: TradeDecision,
    scenario: Optional[BudgetScenario] = None,
) -> str:
    """The measured-figures brief handed to a model, when one is enabled."""
    technical = inputs.technical
    setup = classification.primary
    rr = plan.risk_reward if plan else None

    sections: List[str] = [f"SYMBOL: {inputs.symbol}" + (f" ({inputs.name})" if inputs.name else "")]

    price_bits = [
        _line("last price", technical.price if technical else None),
        _line("session", technical.as_of if technical else None),
        _line("data status", technical.status if technical else None),
        _line("technical score", technical.score.total if technical and technical.score else None),
    ]
    sections.append("PRICE: " + "; ".join(b for b in price_bits if b) or "PRICE: not available")

    sections.append(
        "SIGNALS: "
        + "; ".join(
            f"{s.label} {s.direction:+.2f} (strength {s.strength:.2f}, confidence "
            f"{s.confidence:.2f}) - {s.detail}"
            for s in fusion.available_signals
        )
        + (
            " | NOT MEASURED: " + "; ".join(fusion.missing)
            if fusion.missing else ""
        )
    )
    sections.append(f"FUSED: {fusion.explanation}")
    if fusion.conflicts:
        sections.append(
            "CONFLICTS: " + "; ".join(f"{c.headline} - {c.detail}" for c in fusion.conflicts)
        )
    if fusion.vetoes:
        sections.append(
            "VETOES: " + "; ".join(f"{v.headline} ({v.effect}) - {v.detail}" for v in fusion.vetoes)
        )

    sections.append(f"SETUP: {classification.conclusion}")
    if setup is not None:
        sections.append(
            f"SETUP DETAIL: {setup.name}, status {setup.status} ({setup.status_meaning}), "
            f"quality {setup.quality}. Evidence: {'; '.join(setup.evidence) or 'none recorded'}. "
            f"Confirmation needed: {'; '.join(setup.confirmation_conditions) or 'none'}. "
            f"Invalidation: {'; '.join(setup.invalidation) or 'none recorded'}."
        )

    if plan is not None and plan.available and rr is not None and rr.valid:
        sections.append(
            f"LEVELS: entry zone {plan.entry_zone_low} to {plan.entry_zone_high}; trigger: "
            f"{plan.entry_trigger}; stop {plan.stop_loss} ({plan.stop_basis}); target 1 "
            f"{plan.target1} ({plan.target1_basis}); target 2 {plan.target2}. {rr.summary}"
        )
        sections.append(
            f"ENTRY TIMING: immediate entry justified = {plan.immediate_entry_justified}; "
            f"{plan.waiting_rationale}"
        )
    elif plan is not None:
        sections.append(
            "LEVELS: no valid plan. Refused because: " + "; ".join(plan.refused_because)
        )

    sections.append(
        f"OPPORTUNITY: {opportunity.score} / 100 ({opportunity.band}), confidence "
        f"{opportunity.confidence}. {opportunity.explanation}"
    )
    sections.append(
        "CRITIC: verdict " + critic.verdict + ". " + critic.counter_thesis
        + (
            " Concerns: " + "; ".join(f"{c.headline} [{c.severity}] - {c.evidence}" for c in critic.concerns)
            if critic.concerns else ""
        )
    )
    sections.append(f"DECISION: {decision.decision}. {decision.rationale}")
    if scenario is not None:
        sections.append(f"BUDGET: {scenario.summary}")

    sections.append("RULES FOR YOUR ANSWER: " + AI_RULES)
    return "\n\n".join(sections)


def deterministic_reasoning(
    inputs: DecisionInputs,
    fusion: FusionResult,
    classification: SetupClassification,
    plan: Optional[TradeLevelPlan],
    opportunity: OpportunityEvaluation,
    critic: CriticReport,
    decision: TradeDecision,
    safety: SafetyReport,
) -> dict:
    """The structured explanation the API returns whether or not AI is enabled."""
    setup = classification.primary
    rr = plan.risk_reward if plan else None

    why_interesting: List[str] = []
    if setup is not None:
        why_interesting.append(
            f"{setup.name} is {setup.status.replace('_', ' ').lower()} on this chart, with "
            f"{setup.quality} quality."
        )
    why_interesting.extend(fusion.agreements[:3])
    for signal in fusion.bullish_signals[:3]:
        why_interesting.append(f"{signal.label}: {signal.detail}")

    why_it_might_fail: List[str] = [c.headline + " - " + c.evidence for c in critic.concerns[:4]]
    why_it_might_fail.extend(f"{c.headline}: {c.detail}" for c in fusion.conflicts[:2])

    entry_challenge: List[str] = []
    if plan is not None and plan.available:
        entry_challenge.append(plan.waiting_rationale)
        if rr is not None and rr.risk_reward_worst_fill is not None:
            entry_challenge.append(
                f"The ratio is {rr.risk_reward}:1 at the zone midpoint but "
                f"{rr.risk_reward_worst_fill}:1 at the worst fill, so where in the zone the "
                f"order fills matters more than the headline number."
            )
    elif plan is not None:
        entry_challenge.extend(plan.refused_because[:3])

    stop_reasoning = (
        plan.stop_rationale if plan is not None and plan.stop_rationale
        else f"The stop sits at {plan.stop_loss} ({plan.stop_basis})." if plan and plan.stop_loss
        else "No stop could be placed on a level whose loss would invalidate the setup."
    )
    target_reasoning = (
        plan.target_rationale if plan is not None and plan.target_rationale
        else f"The first target is {plan.target1} ({plan.target1_basis})."
        if plan and plan.target1
        else "No target has a technical basis, so none is quoted."
    )

    what_must_happen: List[str] = list(decision.conditions_to_satisfy)
    if not what_must_happen and setup is not None:
        what_must_happen = list(setup.confirmation_conditions)

    return {
        "why_interesting": why_interesting,
        "why_it_might_fail": why_it_might_fail,
        "entry_challenge": entry_challenge,
        "stop_reasoning": stop_reasoning,
        "target_reasoning": target_reasoning,
        "what_must_happen_next": what_must_happen,
        "invalidation": list(dict.fromkeys(critic.invalidation_conditions)),
        "news_relevance": (
            inputs.news.note or "News was retrieved and is summarised in the signals above."
            if inputs.news is not None and not inputs.news.unavailable_reason
            else "No news was retrieved, so adverse news cannot be ruled out."
        ),
        "market_conditions": (
            f"{inputs.market.regime_label or inputs.market.regime}"
            + (f", posture {inputs.market.posture}" if inputs.market.posture else "")
            if inputs.market.available
            else inputs.market.unavailable_reason or "The market regime was not retrieved."
        ),
        "waiting_or_entering": (
            plan.waiting_rationale if plan is not None and plan.waiting_rationale
            else "There is no plan to enter, so waiting is the only option."
        ),
        "data_limitations": safety.reasons(),
        "generated_by": "deterministic engines",
    }
