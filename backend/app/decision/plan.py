"""The structured trade plan (section 10).

One object that holds everything a reader needs to judge the trade: who the
company is, what the decision is and why, the conditional levels, the
arithmetic, the evidence on both sides, the critic's case against, and what
must happen next.

Assembly only - every field here was computed by one of the engines in this
package. Nothing is derived for the first time in this module, which is what
makes the plan auditable: each number can be traced to the engine that produced
it and to the data that engine read.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional

from app.decision.classify import SetupClassification
from app.decision.critic import CriticReport
from app.decision.decision import TradeDecision
from app.decision.inputs import DecisionInputs
from app.decision.levels import TradeLevelPlan
from app.decision.opportunity import OpportunityEvaluation
from app.decision.safety import SafetyReport
from app.decision.scenarios import BudgetScenario
from app.decision.signals import FusionResult

NOTICE = (
    "A research trade plan assembled from retrieved market data. Every level is conditional "
    "and hypothetical, no order is placed, no profit is promised, and the scenario figures "
    "are arithmetic rather than forecasts. Not investment advice."
)


@dataclass
class TradePlan:
    # --- identity ---------------------------------------------------------
    symbol: str
    name: Optional[str] = None
    exchange: str = "NSE"
    sector: Optional[str] = None
    generated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    as_of: Optional[str] = None

    # --- decision ----------------------------------------------------------
    decision: str = "NO_TRADE"
    decision_definition: str = ""
    decision_rationale: str = ""
    setup_name: Optional[str] = None
    setup_status: Optional[str] = None
    setup_quality: Optional[str] = None
    opportunity_score: Optional[float] = None
    technical_score: Optional[float] = None
    fused_signal: Optional[float] = None
    fundamental_assessment: str = ""
    news_assessment: str = ""
    market_regime: str = ""
    actionable_now: bool = False

    # --- entry -------------------------------------------------------------
    entry_zone_low: Optional[float] = None
    entry_zone_high: Optional[float] = None
    entry_trigger: Optional[str] = None
    entry_rationale: str = ""
    confirmation_conditions: List[str] = field(default_factory=list)

    # --- exit --------------------------------------------------------------
    stop_loss: Optional[float] = None
    stop_rationale: str = ""
    target1: Optional[float] = None
    target2: Optional[float] = None
    target_rationale: str = ""
    invalidation: List[str] = field(default_factory=list)

    # --- risk/reward -------------------------------------------------------
    risk_per_share: Optional[float] = None
    reward_per_share: Optional[float] = None
    risk_reward: Optional[float] = None
    risk_reward_worst_fill: Optional[float] = None
    risk_pct: Optional[float] = None
    reward_pct: Optional[float] = None
    reward_pct_t2: Optional[float] = None
    meets_risk_reward_threshold: Optional[bool] = None
    risk_reward_summary: str = ""

    # --- intelligence ------------------------------------------------------
    bullish_evidence: List[str] = field(default_factory=list)
    bearish_evidence: List[str] = field(default_factory=list)
    fundamental_strengths: List[str] = field(default_factory=list)
    fundamental_weaknesses: List[str] = field(default_factory=list)
    catalysts: List[str] = field(default_factory=list)
    news: List[str] = field(default_factory=list)
    event_risks: List[str] = field(default_factory=list)
    signal_conflicts: List[str] = field(default_factory=list)

    # --- critic ------------------------------------------------------------
    counter_thesis: str = ""
    critic_verdict: str = "PASS"
    failure_scenarios: List[str] = field(default_factory=list)
    major_concerns: List[str] = field(default_factory=list)

    # --- budget ------------------------------------------------------------
    budget: Optional[BudgetScenario] = None

    # --- conclusion --------------------------------------------------------
    why_worth_considering: List[str] = field(default_factory=list)
    why_it_might_fail: List[str] = field(default_factory=list)
    what_must_happen_next: List[str] = field(default_factory=list)
    waiting_or_entering: str = ""
    data_limitations: List[str] = field(default_factory=list)
    missing_information: List[str] = field(default_factory=list)
    reasoning: Dict[str, object] = field(default_factory=dict)
    ai_status: str = ""
    ai_summary: Optional[str] = None
    notice: str = NOTICE


def _fundamental_assessment(inputs: DecisionInputs) -> str:
    view = inputs.fundamental
    if view is None or view.unavailable_reason:
        return (view.unavailable_reason if view else None) or "No fundamentals were retrieved."
    parts = []
    if view.quality_score is not None:
        parts.append(f"Quality {view.quality_score:.0f}/100 ({view.quality_band})")
    if view.revenue_growth is not None:
        parts.append(f"revenue growth {view.revenue_growth:+.1f}%")
    if view.net_margin is not None:
        parts.append(f"net margin {view.net_margin:.1f}%")
    if view.debt_to_equity is not None:
        parts.append(f"debt/equity {view.debt_to_equity:.2f}")
    counts = view.red_flag_counts or {}
    if counts:
        parts.append(
            f"{counts.get('HIGH', 0)} high / {counts.get('MEDIUM', 0)} medium red flag(s)"
        )
    return "; ".join(parts) or "No fundamental figure could be computed."


def _news_assessment(inputs: DecisionInputs) -> str:
    view = inputs.news
    if view is None or view.unavailable_reason:
        return (
            (view.unavailable_reason if view else None)
            or "No news was retrieved, which is not the same as there being none."
        )
    return (
        f"{view.event_count} event(s) from {view.article_count} article(s): "
        f"{len(view.positive_catalysts)} positive, {len(view.negative_catalysts)} negative, "
        f"{len(view.high_impact)} high impact."
    )


def build_trade_plan(
    inputs: DecisionInputs,
    fusion: FusionResult,
    classification: SetupClassification,
    levels: Optional[TradeLevelPlan],
    opportunity: OpportunityEvaluation,
    critic: CriticReport,
    decision: TradeDecision,
    safety: SafetyReport,
    reasoning: Dict[str, object],
    scenario: Optional[BudgetScenario] = None,
    ai_status: str = "",
    ai_summary: Optional[str] = None,
) -> TradePlan:
    """Assemble the plan. No new analysis happens here."""
    technical = inputs.technical
    setup = classification.primary
    rr = levels.risk_reward if levels else None

    plan = TradePlan(
        symbol=inputs.symbol,
        name=inputs.name,
        exchange=inputs.exchange,
        sector=inputs.sector or inputs.market.sector_name,
        as_of=technical.as_of.isoformat() if technical and technical.as_of else None,
        decision=decision.decision,
        decision_definition=decision.definition,
        decision_rationale=decision.rationale,
        actionable_now=decision.actionable_now,
        setup_name=setup.name if setup else None,
        setup_status=setup.status if setup else None,
        setup_quality=setup.quality if setup else None,
        opportunity_score=opportunity.score,
        technical_score=technical.score.total if technical and technical.score else None,
        fused_signal=fusion.score,
        fundamental_assessment=_fundamental_assessment(inputs),
        news_assessment=_news_assessment(inputs),
        market_regime=(
            f"{inputs.market.regime_label or inputs.market.regime}"
            if inputs.market.available
            else inputs.market.unavailable_reason or "not retrieved"
        ),
        critic_verdict=critic.verdict,
        counter_thesis=critic.counter_thesis,
        failure_scenarios=list(dict.fromkeys(critic.failure_scenarios)),
        major_concerns=[
            f"{c.headline} [{c.severity}]: {c.evidence}"
            for c in critic.concerns
            if c.severity in ("high", "critical")
        ],
        budget=scenario,
        missing_information=list(fusion.missing),
        reasoning=reasoning,
        ai_status=ai_status,
        ai_summary=ai_summary,
    )

    # --- entry and exit ----------------------------------------------------
    if levels is not None:
        plan.entry_zone_low = levels.entry_zone_low
        plan.entry_zone_high = levels.entry_zone_high
        plan.entry_trigger = levels.entry_trigger
        plan.entry_rationale = levels.entry_rationale or (
            "; ".join(levels.refused_because) if levels.refused_because else ""
        )
        plan.confirmation_conditions = list(dict.fromkeys(levels.confirmation_conditions))
        plan.stop_loss = levels.stop_loss
        plan.stop_rationale = str(reasoning.get("stop_reasoning", levels.stop_rationale))
        plan.target1 = levels.target1
        plan.target2 = levels.target2
        plan.target_rationale = str(reasoning.get("target_reasoning", levels.target_rationale))
        plan.invalidation = list(dict.fromkeys(levels.invalidation))

    if rr is not None and rr.valid:
        plan.risk_per_share = rr.risk_per_share
        plan.reward_per_share = rr.reward_per_share
        plan.risk_reward = rr.risk_reward
        plan.risk_reward_worst_fill = rr.risk_reward_worst_fill
        plan.risk_pct = rr.risk_pct
        plan.reward_pct = rr.reward_pct
        plan.reward_pct_t2 = rr.reward_pct_t2
        plan.meets_risk_reward_threshold = rr.meets_threshold
        plan.risk_reward_summary = rr.summary
    elif rr is not None:
        plan.risk_reward_summary = rr.summary

    # --- intelligence -------------------------------------------------------
    plan.bullish_evidence = list(dict.fromkeys(opportunity.supporting_evidence))
    plan.bearish_evidence = list(dict.fromkeys(opportunity.contradictory_evidence))
    plan.signal_conflicts = [f"{c.headline}: {c.detail}" for c in fusion.conflicts]

    view = inputs.fundamental
    if view is not None and not view.unavailable_reason:
        if view.quality_score is not None and view.quality_score >= 60:
            plan.fundamental_strengths.append(
                f"Quality {view.quality_score:.0f}/100 ({view.quality_band})."
            )
        for label, value, good in (
            ("Revenue growth", view.revenue_growth, lambda v: v > 0),
            ("Profit growth", view.profit_growth, lambda v: v > 0),
            ("ROCE", view.roce, lambda v: v >= 12),
            ("Cash conversion", view.cash_conversion, lambda v: v >= 0.8),
        ):
            if value is None:
                continue
            target = plan.fundamental_strengths if good(value) else plan.fundamental_weaknesses
            target.append(f"{label} {value:+.2f}.")
        plan.fundamental_weaknesses.extend(
            f"High-severity red flag: {flag}" for flag in view.high_severity_flags
        )

    news_view = inputs.news
    if news_view is not None and not news_view.unavailable_reason:
        plan.catalysts = list(news_view.positive_catalysts)
        plan.news = list(news_view.positive_catalysts) + list(news_view.negative_catalysts)
        if news_view.event_risk_within_days is not None:
            plan.event_risks.append(
                f"A high-importance event is {news_view.event_risk_within_days} day(s) away."
            )
    if inputs.events is not None:
        plan.event_risks.extend(
            f"{a.event.title} {a.timing} ({a.importance} importance)"
            for a in inputs.events.upcoming[:4]
        )

    # --- conclusion ---------------------------------------------------------
    plan.why_worth_considering = list(dict.fromkeys(reasoning.get("why_interesting", [])))  # type: ignore[arg-type]
    plan.why_it_might_fail = list(dict.fromkeys(reasoning.get("why_it_might_fail", [])))  # type: ignore[arg-type]
    plan.what_must_happen_next = list(
        dict.fromkeys(reasoning.get("what_must_happen_next", []))  # type: ignore[arg-type]
    ) or list(decision.conditions_to_satisfy)
    plan.waiting_or_entering = str(reasoning.get("waiting_or_entering", ""))
    plan.data_limitations = safety.reasons()
    return plan
