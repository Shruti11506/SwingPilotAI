"""Schemas for the Phase 6 Trade Setup & Decision API (sections 10 and 14).

Every optional field that can be absent travels with the reason it is absent,
so a consumer never has to guess whether a null means zero, unknown or refused.
"""

from datetime import datetime
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field

Decision = Literal[
    "STRONG_CANDIDATE", "CANDIDATE", "WATCHLIST",
    "WAIT_FOR_CONFIRMATION", "NO_TRADE", "REJECTED",
]
CriticVerdict = Literal["PASS", "CAUTION", "FAIL"]
SetupStatus = Literal[
    "FORMING", "DEVELOPING", "APPROACHING_TRIGGER", "TRIGGERED",
    "CONFIRMED", "FAILED", "INVALIDATED", "EXPIRED",
]
RiskPreference = Literal["low", "moderate", "high"]
Horizon = Literal["1w", "2w", "1m", "3m"]


# --------------------------------------------------------------------------- #
# Requests
# --------------------------------------------------------------------------- #
class PreferencesIn(BaseModel):
    """Section 11's user inputs. Every one is optional."""

    capital: Optional[float] = Field(None, gt=0, description="Available capital in rupees")
    horizon: Horizon = "2w"
    risk_preference: RiskPreference = "moderate"
    max_positions: Optional[int] = Field(None, ge=1, le=50)
    preferred_sectors: List[str] = Field(default_factory=list, max_length=12)
    excluded_symbols: List[str] = Field(default_factory=list, max_length=50)
    existing_positions: List[str] = Field(default_factory=list, max_length=50)
    max_acceptable_loss: Optional[float] = Field(None, gt=0)


class ComparisonIn(BaseModel):
    symbols: List[str] = Field(..., min_length=1, max_length=8)
    preferences: PreferencesIn = Field(default_factory=PreferencesIn)
    refresh: bool = False


class RiskRewardIn(BaseModel):
    """Price a caller's own levels. No fetching, pure arithmetic."""

    entry_low: Optional[float] = Field(None, gt=0)
    entry_high: Optional[float] = Field(None, gt=0)
    stop_loss: float = Field(..., gt=0)
    target1: float = Field(..., gt=0)
    target2: Optional[float] = Field(None, gt=0)
    direction: Literal["long", "short"] = "long"
    risk_preference: RiskPreference = "moderate"


# --------------------------------------------------------------------------- #
# Signals and fusion
# --------------------------------------------------------------------------- #
class SignalOut(BaseModel):
    key: str
    label: str
    direction: float = 0.0
    strength: float = 0.0
    confidence: float = 0.0
    detail: str = ""
    evidence: List[str] = Field(default_factory=list)
    available: bool = True
    stale: bool = False
    unavailable_reason: Optional[str] = None
    word: str = "neutral"


class ConflictOut(BaseModel):
    key: str
    headline: str
    detail: str
    severity: str
    signals: List[str] = Field(default_factory=list)


class VetoOut(BaseModel):
    key: str
    headline: str
    detail: str
    effect: str


class FusionOut(BaseModel):
    symbol: str
    score: Optional[float] = None
    label: str = "unknown"
    signals: List[SignalOut] = Field(default_factory=list)
    agreements: List[str] = Field(default_factory=list)
    conflicts: List[ConflictOut] = Field(default_factory=list)
    vetoes: List[VetoOut] = Field(default_factory=list)
    weak_evidence: List[str] = Field(default_factory=list)
    missing: List[str] = Field(default_factory=list)
    stale: List[str] = Field(default_factory=list)
    coverage: float = 0.0
    weights_used: Dict[str, float] = Field(default_factory=dict)
    methodology: str = ""
    explanation: str = ""


# --------------------------------------------------------------------------- #
# Setup classification
# --------------------------------------------------------------------------- #
class ClassifiedSetupOut(BaseModel):
    key: str
    name: str
    description: str
    status: SetupStatus
    status_meaning: str = ""
    direction: str = "long"
    quality: str = "low"
    actionable: bool = False
    evidence: List[str] = Field(default_factory=list)
    confirmation_conditions: List[str] = Field(default_factory=list)
    entry_trigger: Optional[str] = None
    invalidation: List[str] = Field(default_factory=list)
    risks: List[str] = Field(default_factory=list)


class SetupClassificationOut(BaseModel):
    symbol: str
    setups: List[ClassifiedSetupOut] = Field(default_factory=list)
    primary: Optional[ClassifiedSetupOut] = None
    conclusion: str = ""
    reasons_none: List[str] = Field(default_factory=list)
    unavailable_reason: Optional[str] = None
    statuses_supported: List[str] = Field(default_factory=list)


# --------------------------------------------------------------------------- #
# Levels and risk/reward
# --------------------------------------------------------------------------- #
class RiskRewardOut(BaseModel):
    direction: str = "long"
    entry_used: Optional[float] = None
    entry_basis: str = ""
    entry_low: Optional[float] = None
    entry_high: Optional[float] = None
    stop_loss: Optional[float] = None
    target1: Optional[float] = None
    target2: Optional[float] = None
    risk_per_share: Optional[float] = None
    reward_per_share: Optional[float] = None
    risk_reward: Optional[float] = None
    risk_reward_t2: Optional[float] = None
    risk_reward_worst_fill: Optional[float] = None
    risk_pct: Optional[float] = None
    reward_pct: Optional[float] = None
    reward_pct_t2: Optional[float] = None
    threshold: float = 1.5
    meets_threshold: Optional[bool] = None
    valid: bool = False
    errors: List[str] = Field(default_factory=list)
    notes: List[str] = Field(default_factory=list)
    summary: str = ""


class TradeLevelsOut(BaseModel):
    symbol: str
    setup_key: Optional[str] = None
    setup_name: Optional[str] = None
    direction: str = "long"
    available: bool = False
    source: str = ""
    entry_zone_low: Optional[float] = None
    entry_zone_high: Optional[float] = None
    entry_trigger: Optional[str] = None
    entry_rationale: str = ""
    immediate_entry_justified: Optional[bool] = None
    waiting_preferred: Optional[bool] = None
    waiting_rationale: str = ""
    confirmation_conditions: List[str] = Field(default_factory=list)
    stop_loss: Optional[float] = None
    stop_basis: str = ""
    stop_rationale: str = ""
    target1: Optional[float] = None
    target1_basis: str = ""
    target2: Optional[float] = None
    target2_basis: str = ""
    target_rationale: str = ""
    invalidation: List[str] = Field(default_factory=list)
    risk_reward: Optional[RiskRewardOut] = None
    refused_because: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    disclaimer: str = ""


# --------------------------------------------------------------------------- #
# Opportunity, safety, critic, decision
# --------------------------------------------------------------------------- #
class OpportunityComponentOut(BaseModel):
    key: str
    label: str
    score: Optional[float] = None
    weight: float
    detail: str


class OpportunityOut(BaseModel):
    symbol: str
    name: Optional[str] = None
    score: Optional[float] = None
    band: str = "unscored"
    components: List[OpportunityComponentOut] = Field(default_factory=list)
    supporting_evidence: List[str] = Field(default_factory=list)
    contradictory_evidence: List[str] = Field(default_factory=list)
    risks: List[str] = Field(default_factory=list)
    missing_information: List[str] = Field(default_factory=list)
    setup_quality: str = "none"
    setup_status: Optional[str] = None
    data_quality: str = ""
    coverage: float = 0.0
    confidence: str = "low"
    explanation: str = ""
    disclaimer: str = ""
    evaluated_at: Optional[datetime] = None
    weights: Dict[str, float] = Field(default_factory=dict)


class SafetyFindingOut(BaseModel):
    key: str
    label: str
    severity: str
    detail: str


class SafetyOut(BaseModel):
    symbol: str
    actionable: bool = True
    verdict: str = ""
    confidence_factor: float = 1.0
    price_age_days: Optional[int] = None
    findings: List[SafetyFindingOut] = Field(default_factory=list)
    checks_performed: List[str] = Field(default_factory=list)
    checks_skipped: List[str] = Field(default_factory=list)


class ConcernOut(BaseModel):
    key: str
    headline: str
    severity: str
    evidence: str
    failure_scenario: str


class CriticOut(BaseModel):
    symbol: str
    verdict: CriticVerdict = "PASS"
    counter_thesis: str = ""
    concerns: List[ConcernOut] = Field(default_factory=list)
    failure_scenarios: List[str] = Field(default_factory=list)
    unresolved: List[str] = Field(default_factory=list)
    invalidation_conditions: List[str] = Field(default_factory=list)
    checks_performed: List[str] = Field(default_factory=list)
    checks_skipped: List[str] = Field(default_factory=list)
    better_alternative_note: str = ""


class DecisionOut(BaseModel):
    symbol: str
    decision: Decision = "NO_TRADE"
    definition: str = ""
    rationale: str = ""
    primary_reasons: List[str] = Field(default_factory=list)
    blocking_reasons: List[str] = Field(default_factory=list)
    conditions_to_satisfy: List[str] = Field(default_factory=list)
    confidence: str = "low"
    actionable_now: bool = False
    opportunity_score: Optional[float] = None
    critic_verdict: Optional[str] = None
    decided_at: Optional[datetime] = None
    notice: str = ""
    classifications: Dict[str, str] = Field(default_factory=dict)


# --------------------------------------------------------------------------- #
# Budget scenarios
# --------------------------------------------------------------------------- #
class ChargesOut(BaseModel):
    buy_value: float = 0.0
    sell_value: float = 0.0
    brokerage: float = 0.0
    stt: float = 0.0
    exchange: float = 0.0
    sebi: float = 0.0
    stamp_duty: float = 0.0
    gst: float = 0.0
    dp_charges: float = 0.0
    slippage: float = 0.0
    total: float = 0.0
    rates_used: Dict[str, float] = Field(default_factory=dict)
    note: str = ""
    estimated: bool = True


class OutcomeOut(BaseModel):
    label: str
    price: Optional[float] = None
    assumption: str = ""
    gross_pnl: Optional[float] = None
    gross_pct_on_capital_used: Optional[float] = None
    gross_pct_on_total_capital: Optional[float] = None
    estimated_charges: Optional[float] = None
    estimated_net_pnl: Optional[float] = None
    estimated_net_pct_on_capital_used: Optional[float] = None
    proceeds: Optional[float] = None


class BudgetOut(BaseModel):
    symbol: str
    feasible: bool = False
    capital: Optional[float] = None
    entry_price: Optional[float] = None
    entry_basis: str = ""
    shares: int = 0
    capital_used: Optional[float] = None
    capital_unused: Optional[float] = None
    utilisation_pct: Optional[float] = None
    risk_per_share: Optional[float] = None
    total_risk: Optional[float] = None
    total_risk_pct_of_capital: Optional[float] = None
    within_max_loss: Optional[bool] = None
    outcomes: List[OutcomeOut] = Field(default_factory=list)
    charges: Optional[ChargesOut] = None
    notes: List[str] = Field(default_factory=list)
    reasons_infeasible: List[str] = Field(default_factory=list)
    summary: str = ""
    disclaimer: str = ""


# --------------------------------------------------------------------------- #
# The plan, and comparison
# --------------------------------------------------------------------------- #
class TradePlanOut(BaseModel):
    symbol: str
    name: Optional[str] = None
    exchange: str = "NSE"
    sector: Optional[str] = None
    generated_at: Optional[datetime] = None
    as_of: Optional[str] = None

    decision: Decision = "NO_TRADE"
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

    entry_zone_low: Optional[float] = None
    entry_zone_high: Optional[float] = None
    entry_trigger: Optional[str] = None
    entry_rationale: str = ""
    confirmation_conditions: List[str] = Field(default_factory=list)

    stop_loss: Optional[float] = None
    stop_rationale: str = ""
    target1: Optional[float] = None
    target2: Optional[float] = None
    target_rationale: str = ""
    invalidation: List[str] = Field(default_factory=list)

    risk_per_share: Optional[float] = None
    reward_per_share: Optional[float] = None
    risk_reward: Optional[float] = None
    risk_reward_worst_fill: Optional[float] = None
    risk_pct: Optional[float] = None
    reward_pct: Optional[float] = None
    reward_pct_t2: Optional[float] = None
    meets_risk_reward_threshold: Optional[bool] = None
    risk_reward_summary: str = ""

    bullish_evidence: List[str] = Field(default_factory=list)
    bearish_evidence: List[str] = Field(default_factory=list)
    fundamental_strengths: List[str] = Field(default_factory=list)
    fundamental_weaknesses: List[str] = Field(default_factory=list)
    catalysts: List[str] = Field(default_factory=list)
    news: List[str] = Field(default_factory=list)
    event_risks: List[str] = Field(default_factory=list)
    signal_conflicts: List[str] = Field(default_factory=list)

    counter_thesis: str = ""
    critic_verdict: CriticVerdict = "PASS"
    failure_scenarios: List[str] = Field(default_factory=list)
    major_concerns: List[str] = Field(default_factory=list)

    budget: Optional[BudgetOut] = None

    why_worth_considering: List[str] = Field(default_factory=list)
    why_it_might_fail: List[str] = Field(default_factory=list)
    what_must_happen_next: List[str] = Field(default_factory=list)
    waiting_or_entering: str = ""
    data_limitations: List[str] = Field(default_factory=list)
    missing_information: List[str] = Field(default_factory=list)
    reasoning: Dict[str, object] = Field(default_factory=dict)
    ai_status: str = ""
    ai_summary: Optional[str] = None
    notice: str = ""


class RankedCandidateOut(BaseModel):
    symbol: str
    name: Optional[str] = None
    rank: Optional[int] = None
    decision: Decision = "NO_TRADE"
    opportunity_score: Optional[float] = None
    fused_signal: Optional[float] = None
    setup: Optional[str] = None
    setup_status: Optional[str] = None
    setup_quality: Optional[str] = None
    risk_reward: Optional[float] = None
    critic_verdict: Optional[str] = None
    market_regime: Optional[str] = None
    sector_rotation: Optional[str] = None
    affordable: Optional[bool] = None
    shares_affordable: Optional[int] = None
    capital_required: Optional[float] = None
    conflicts: List[str] = Field(default_factory=list)
    blocking_reasons: List[str] = Field(default_factory=list)
    why: str = ""
    error: Optional[str] = None


class ComparisonRowOut(BaseModel):
    key: str
    label: str
    higher_is_better: bool
    values: Dict[str, object] = Field(default_factory=dict)


class ComparisonOut(BaseModel):
    symbols: List[str] = Field(default_factory=list)
    candidates: List[RankedCandidateOut] = Field(default_factory=list)
    recommendation: Optional[str] = None
    recommendation_reason: str = ""
    runner_up: Optional[str] = None
    no_trade: bool = False
    rows: List[ComparisonRowOut] = Field(default_factory=list)
    errors: Dict[str, str] = Field(default_factory=dict)
    notes: List[str] = Field(default_factory=list)
    disclaimer: str = ""


class CapabilitiesOut(BaseModel):
    decisions: Dict[str, str] = Field(default_factory=dict)
    setup_statuses: Dict[str, str] = Field(default_factory=dict)
    signal_weights: Dict[str, float] = Field(default_factory=dict)
    opportunity_weights: Dict[str, float] = Field(default_factory=dict)
    fusion_methodology: str = ""
    risk_reward_thresholds: Dict[str, float] = Field(default_factory=dict)
    charge_rates: Dict[str, float] = Field(default_factory=dict)
    charges_note: str = ""
    tools: List[str] = Field(default_factory=list)
    not_implemented: List[str] = Field(default_factory=list)
