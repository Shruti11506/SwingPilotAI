"""Dataclass -> schema conversion for the Phase 6 API.

Kept apart from the routes so the engines stay free of pydantic and the routes
stay free of field-by-field mapping.
"""

from typing import Optional

from app.decision.classify import (
    STATUS_MEANING,
    ClassifiedSetup,
    SetupClassification,
)
from app.decision.critic import CriticReport
from app.decision.decision import DEFINITIONS, TradeDecision
from app.decision.levels import TradeLevelPlan
from app.decision.opportunity import OpportunityEvaluation
from app.decision.opportunity import WEIGHTS as OPPORTUNITY_WEIGHTS
from app.decision.ranking import CandidateComparison
from app.decision.riskreward import RiskReward
from app.decision.safety import SafetyReport
from app.decision.scenarios import BudgetScenario
from app.decision.signals import FusionResult
from app.decision.plan import TradePlan
from app.schemas import decision as schema


def fusion(symbol: str, value: FusionResult) -> schema.FusionOut:
    return schema.FusionOut(
        symbol=symbol, score=value.score, label=value.label,
        signals=[
            schema.SignalOut(
                key=s.key, label=s.label, direction=s.direction, strength=s.strength,
                confidence=s.confidence, detail=s.detail, evidence=list(s.evidence),
                available=s.available, stale=s.stale,
                unavailable_reason=s.unavailable_reason, word=s.word,
            )
            for s in value.signals
        ],
        agreements=list(value.agreements),
        conflicts=[
            schema.ConflictOut(
                key=c.key, headline=c.headline, detail=c.detail,
                severity=c.severity, signals=list(c.signals),
            )
            for c in value.conflicts
        ],
        vetoes=[
            schema.VetoOut(key=v.key, headline=v.headline, detail=v.detail, effect=v.effect)
            for v in value.vetoes
        ],
        weak_evidence=list(value.weak_evidence), missing=list(value.missing),
        stale=list(value.stale), coverage=value.coverage,
        weights_used=dict(value.weights_used), methodology=value.methodology,
        explanation=value.explanation,
    )


def _setup(value: ClassifiedSetup) -> schema.ClassifiedSetupOut:
    return schema.ClassifiedSetupOut(
        key=value.key, name=value.name, description=value.description, status=value.status,
        status_meaning=value.status_meaning, direction=value.direction, quality=value.quality,
        actionable=value.actionable, evidence=list(value.evidence),
        confirmation_conditions=list(value.confirmation_conditions),
        entry_trigger=value.entry_trigger, invalidation=list(value.invalidation),
        risks=list(value.risks),
    )


def classification(value: SetupClassification) -> schema.SetupClassificationOut:
    return schema.SetupClassificationOut(
        symbol=value.symbol,
        setups=[_setup(s) for s in value.setups],
        primary=_setup(value.primary) if value.primary else None,
        conclusion=value.conclusion, reasons_none=list(value.reasons_none),
        unavailable_reason=value.unavailable_reason,
        statuses_supported=list(STATUS_MEANING),
    )


def risk_reward(value: Optional[RiskReward]) -> Optional[schema.RiskRewardOut]:
    if value is None:
        return None
    return schema.RiskRewardOut(
        direction=value.direction, entry_used=value.entry_used, entry_basis=value.entry_basis,
        entry_low=value.entry_low, entry_high=value.entry_high, stop_loss=value.stop_loss,
        target1=value.target1, target2=value.target2, risk_per_share=value.risk_per_share,
        reward_per_share=value.reward_per_share, risk_reward=value.risk_reward,
        risk_reward_t2=value.risk_reward_t2,
        risk_reward_worst_fill=value.risk_reward_worst_fill,
        risk_pct=value.risk_pct, reward_pct=value.reward_pct,
        reward_pct_t2=value.reward_pct_t2, threshold=value.threshold,
        meets_threshold=value.meets_threshold, valid=value.valid,
        errors=list(value.errors), notes=list(value.notes), summary=value.summary,
    )


def levels(symbol: str, value: TradeLevelPlan) -> schema.TradeLevelsOut:
    return schema.TradeLevelsOut(
        symbol=symbol, setup_key=value.setup_key, setup_name=value.setup_name,
        direction=value.direction, available=value.available, source=value.source,
        entry_zone_low=value.entry_zone_low, entry_zone_high=value.entry_zone_high,
        entry_trigger=value.entry_trigger, entry_rationale=value.entry_rationale,
        immediate_entry_justified=value.immediate_entry_justified,
        waiting_preferred=value.waiting_preferred, waiting_rationale=value.waiting_rationale,
        confirmation_conditions=list(value.confirmation_conditions),
        stop_loss=value.stop_loss, stop_basis=value.stop_basis,
        stop_rationale=value.stop_rationale, target1=value.target1,
        target1_basis=value.target1_basis, target2=value.target2,
        target2_basis=value.target2_basis, target_rationale=value.target_rationale,
        invalidation=list(value.invalidation), risk_reward=risk_reward(value.risk_reward),
        refused_because=list(value.refused_because), warnings=list(value.warnings),
        disclaimer=value.disclaimer,
    )


def opportunity(value: OpportunityEvaluation) -> schema.OpportunityOut:
    return schema.OpportunityOut(
        symbol=value.symbol, name=value.name, score=value.score, band=value.band,
        components=[
            schema.OpportunityComponentOut(
                key=c.key, label=c.label, score=c.score, weight=c.weight, detail=c.detail
            )
            for c in value.components
        ],
        supporting_evidence=list(value.supporting_evidence),
        contradictory_evidence=list(value.contradictory_evidence),
        risks=list(value.risks), missing_information=list(value.missing_information),
        setup_quality=value.setup_quality, setup_status=value.setup_status,
        data_quality=value.data_quality, coverage=value.coverage,
        confidence=value.confidence, explanation=value.explanation,
        disclaimer=value.disclaimer, evaluated_at=value.evaluated_at,
        weights=dict(OPPORTUNITY_WEIGHTS),
    )


def safety(symbol: str, value: SafetyReport) -> schema.SafetyOut:
    return schema.SafetyOut(
        symbol=symbol, actionable=value.actionable, verdict=value.verdict,
        confidence_factor=value.confidence_factor, price_age_days=value.price_age_days,
        findings=[
            schema.SafetyFindingOut(
                key=f.key, label=f.label, severity=f.severity, detail=f.detail
            )
            for f in value.findings
        ],
        checks_performed=list(value.checks_performed),
        checks_skipped=list(value.checks_skipped),
    )


def critic(value: CriticReport) -> schema.CriticOut:
    return schema.CriticOut(
        symbol=value.symbol, verdict=value.verdict, counter_thesis=value.counter_thesis,
        concerns=[
            schema.ConcernOut(
                key=c.key, headline=c.headline, severity=c.severity,
                evidence=c.evidence, failure_scenario=c.failure_scenario,
            )
            for c in value.concerns
        ],
        failure_scenarios=list(value.failure_scenarios),
        unresolved=list(value.unresolved),
        invalidation_conditions=list(dict.fromkeys(value.invalidation_conditions)),
        checks_performed=list(value.checks_performed),
        checks_skipped=list(value.checks_skipped),
        better_alternative_note=value.better_alternative_note,
    )


def decision(value: TradeDecision) -> schema.DecisionOut:
    return schema.DecisionOut(
        symbol=value.symbol, decision=value.decision, definition=value.definition,
        rationale=value.rationale, primary_reasons=list(value.primary_reasons),
        blocking_reasons=list(value.blocking_reasons),
        conditions_to_satisfy=list(value.conditions_to_satisfy),
        confidence=value.confidence, actionable_now=value.actionable_now,
        opportunity_score=value.opportunity_score, critic_verdict=value.critic_verdict,
        decided_at=value.decided_at, notice=value.notice,
        classifications=dict(DEFINITIONS),
    )


def budget(value: Optional[BudgetScenario]) -> Optional[schema.BudgetOut]:
    if value is None:
        return None
    charges = value.charges
    return schema.BudgetOut(
        symbol=value.symbol, feasible=value.feasible, capital=value.capital,
        entry_price=value.entry_price, entry_basis=value.entry_basis, shares=value.shares,
        capital_used=value.capital_used, capital_unused=value.capital_unused,
        utilisation_pct=value.utilisation_pct, risk_per_share=value.risk_per_share,
        total_risk=value.total_risk,
        total_risk_pct_of_capital=value.total_risk_pct_of_capital,
        within_max_loss=value.within_max_loss,
        outcomes=[
            schema.OutcomeOut(
                label=o.label, price=o.price, assumption=o.assumption,
                gross_pnl=o.gross_pnl,
                gross_pct_on_capital_used=o.gross_pct_on_capital_used,
                gross_pct_on_total_capital=o.gross_pct_on_total_capital,
                estimated_charges=o.estimated_charges,
                estimated_net_pnl=o.estimated_net_pnl,
                estimated_net_pct_on_capital_used=o.estimated_net_pct_on_capital_used,
                proceeds=o.proceeds,
            )
            for o in value.outcomes
        ],
        charges=(
            schema.ChargesOut(
                buy_value=charges.buy_value, sell_value=charges.sell_value,
                brokerage=charges.brokerage, stt=charges.stt, exchange=charges.exchange,
                sebi=charges.sebi, stamp_duty=charges.stamp_duty, gst=charges.gst,
                dp_charges=charges.dp_charges, slippage=charges.slippage,
                total=charges.total, rates_used=dict(charges.rates_used),
                note=charges.note, estimated=charges.estimated,
            )
            if charges is not None else None
        ),
        notes=list(value.notes), reasons_infeasible=list(value.reasons_infeasible),
        summary=value.summary, disclaimer=value.disclaimer,
    )


def trade_plan(value: TradePlan) -> schema.TradePlanOut:
    payload = {
        field: getattr(value, field)
        for field in schema.TradePlanOut.model_fields
        if field not in ("budget",) and hasattr(value, field)
    }
    payload["budget"] = budget(value.budget)
    return schema.TradePlanOut(**payload)


def comparison(value: CandidateComparison) -> schema.ComparisonOut:
    return schema.ComparisonOut(
        symbols=list(value.symbols),
        candidates=[
            schema.RankedCandidateOut(
                symbol=c.symbol, name=c.name, rank=c.rank, decision=c.decision,
                opportunity_score=c.opportunity_score, fused_signal=c.fused_signal,
                setup=c.setup, setup_status=c.setup_status, setup_quality=c.setup_quality,
                risk_reward=c.risk_reward, critic_verdict=c.critic_verdict,
                market_regime=c.market_regime, sector_rotation=c.sector_rotation,
                affordable=c.affordable, shares_affordable=c.shares_affordable,
                capital_required=c.capital_required, conflicts=list(c.conflicts),
                blocking_reasons=list(c.blocking_reasons), why=c.why, error=c.error,
            )
            for c in value.candidates
        ],
        recommendation=value.recommendation,
        recommendation_reason=value.recommendation_reason,
        runner_up=value.runner_up, no_trade=value.no_trade,
        rows=[
            schema.ComparisonRowOut(
                key=r["key"], label=r["label"],
                higher_is_better=bool(r["higher_is_better"]), values=r["values"],
            )
            for r in value.rows
        ],
        errors=dict(value.errors), notes=list(value.notes), disclaimer=value.disclaimer,
    )
