"""Schemas for the Phase 7 Risk Management API (sections 16 and 17)."""

from datetime import date, datetime
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field

Verdict = Literal[
    "APPROVED", "APPROVED_REDUCED_SIZE", "WARNING", "REJECTED", "BLOCKED_BY_RISK_LIMIT",
]
Preset = Literal["conservative", "moderate", "aggressive", "custom"]
RiskAction = Literal["normal", "caution", "reduced_risk", "trading_blocked"]
Direction = Literal["long", "short"]


# --------------------------------------------------------------------------- #
# Risk profile
# --------------------------------------------------------------------------- #
class RiskProfileOut(BaseModel):
    name: str
    preset: Preset
    total_capital: float
    deployed_capital: float
    available_cash: float
    max_risk_per_trade_pct: float
    min_risk_reward: float
    max_portfolio_risk_pct: float
    max_capital_deployment_pct: float
    max_open_positions: int
    max_positions_per_sector: int
    max_stock_exposure_pct: float
    max_sector_exposure_pct: float
    max_correlated_group_exposure_pct: float
    restrict_correlated_exposure: bool
    max_daily_loss_pct: float
    max_weekly_loss_pct: float
    max_drawdown_pct: float
    include_unrealized_in_loss_limits: bool
    drawdown_caution_pct: float
    drawdown_reduced_risk_pct: float
    drawdown_block_pct: float
    reduced_risk_factor: float
    reduce_risk_after_consecutive_losses: Optional[int] = None
    consecutive_loss_risk_factor: float
    slippage_pct: float
    min_avg_traded_value: float
    max_position_vs_adv_pct: float
    event_risk_days: int
    event_risk_size_factor: float
    horizon: str
    prohibit_averaging_down: bool
    # derived, read-only
    max_risk_per_trade_amount: float
    max_portfolio_risk_amount: float
    max_deployable_amount: float
    persisted: bool = False
    note: str = ""


class RiskProfileUpdateIn(BaseModel):
    """Every field optional: a partial update over the active profile."""

    preset: Optional[Preset] = None
    name: Optional[str] = Field(None, max_length=128)
    total_capital: Optional[float] = Field(None, gt=0)
    deployed_capital: Optional[float] = Field(None, ge=0)
    available_cash: Optional[float] = Field(None, ge=0)
    max_risk_per_trade_pct: Optional[float] = Field(None, gt=0, le=100)
    min_risk_reward: Optional[float] = Field(None, gt=0)
    max_portfolio_risk_pct: Optional[float] = Field(None, gt=0, le=100)
    max_capital_deployment_pct: Optional[float] = Field(None, gt=0, le=100)
    max_open_positions: Optional[int] = Field(None, ge=1, le=100)
    max_positions_per_sector: Optional[int] = Field(None, ge=1, le=100)
    max_stock_exposure_pct: Optional[float] = Field(None, gt=0, le=100)
    max_sector_exposure_pct: Optional[float] = Field(None, gt=0, le=100)
    max_correlated_group_exposure_pct: Optional[float] = Field(None, gt=0, le=100)
    restrict_correlated_exposure: Optional[bool] = None
    max_daily_loss_pct: Optional[float] = Field(None, gt=0, le=100)
    max_weekly_loss_pct: Optional[float] = Field(None, gt=0, le=100)
    max_drawdown_pct: Optional[float] = Field(None, gt=0, le=100)
    include_unrealized_in_loss_limits: Optional[bool] = None
    drawdown_caution_pct: Optional[float] = Field(None, gt=0, le=100)
    drawdown_reduced_risk_pct: Optional[float] = Field(None, gt=0, le=100)
    drawdown_block_pct: Optional[float] = Field(None, gt=0, le=100)
    reduced_risk_factor: Optional[float] = Field(None, gt=0, le=1)
    reduce_risk_after_consecutive_losses: Optional[int] = Field(None, ge=1)
    slippage_pct: Optional[float] = Field(None, ge=0, le=10)
    min_avg_traded_value: Optional[float] = Field(None, ge=0)
    max_position_vs_adv_pct: Optional[float] = Field(None, gt=0, le=100)
    event_risk_days: Optional[int] = Field(None, ge=0, le=30)
    event_risk_size_factor: Optional[float] = Field(None, ge=0, le=1)
    horizon: Optional[str] = None
    prohibit_averaging_down: Optional[bool] = None


# --------------------------------------------------------------------------- #
# Positions and portfolio
# --------------------------------------------------------------------------- #
class PositionIn(BaseModel):
    symbol: str
    quantity: int = Field(..., gt=0)
    entry_price: float = Field(..., gt=0)
    stop_loss: Optional[float] = Field(None, gt=0)
    target1: Optional[float] = Field(None, gt=0)
    target2: Optional[float] = Field(None, gt=0)
    current_price: Optional[float] = Field(None, gt=0)
    sector: Optional[str] = None
    direction: Direction = "long"
    status: Literal["open", "pending", "closed"] = "open"
    opened_at: Optional[date] = None


class PositionRiskOut(BaseModel):
    symbol: str
    quantity: int
    entry_price: float
    current_price: Optional[float] = None
    stop_loss: Optional[float] = None
    sector: Optional[str] = None
    capital_deployed: float
    market_value: float
    unrealized_pnl: Optional[float] = None
    original_risk: Optional[float] = None
    current_risk_at_stop: Optional[float] = None
    risk_pct_of_capital: Optional[float] = None
    exposure_pct: Optional[float] = None
    stop_breached: Optional[bool] = None
    gap_risk: Optional[float] = None
    status: str
    note: str = ""


class ExposureBucketOut(BaseModel):
    key: str
    capital: float
    risk: float
    exposure_pct: float
    position_count: int
    over_limit: bool = False
    limit_pct: Optional[float] = None


class PortfolioRiskOut(BaseModel):
    total_capital: float
    total_market_value: float
    total_deployed: float
    available_cash: float
    deployment_pct: float
    total_exposure_pct: float
    total_planned_risk: float
    portfolio_risk_pct: float
    remaining_risk_capacity: float
    total_unrealized: Optional[float] = None
    total_gap_risk: float
    position_count: int
    positions: List[PositionRiskOut] = Field(default_factory=list)
    stock_exposure: List[ExposureBucketOut] = Field(default_factory=list)
    sector_exposure: List[ExposureBucketOut] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    breaches: List[str] = Field(default_factory=list)
    notes: List[str] = Field(default_factory=list)


# --------------------------------------------------------------------------- #
# Sizing and assessment
# --------------------------------------------------------------------------- #
class ProposalIn(BaseModel):
    symbol: str
    entry_price: float = Field(..., gt=0)
    stop_loss: float = Field(..., gt=0)
    target1: Optional[float] = Field(None, gt=0)
    target2: Optional[float] = Field(None, gt=0)
    direction: Direction = "long"
    sector: Optional[str] = None
    requested_quantity: Optional[int] = Field(None, gt=0)
    avg_traded_value_20d: Optional[float] = Field(None, ge=0)
    days_to_event: Optional[int] = Field(None, ge=0)
    risk_reward: Optional[float] = Field(None, gt=0)
    opportunity_score: Optional[float] = None
    decision: Optional[str] = None
    name: Optional[str] = None


class ConstraintCeilingOut(BaseModel):
    key: str
    label: str
    max_quantity: Optional[int] = None
    detail: str
    applied: bool = True


class NetRiskOut(BaseModel):
    quantity: int
    capital_required: float
    gross_risk: float
    estimated_entry_charges: float
    estimated_exit_charges_at_stop: float
    estimated_slippage: float
    net_risk_at_stop: float
    target1_gross_reward: Optional[float] = None
    target1_net_reward: Optional[float] = None
    target2_gross_reward: Optional[float] = None
    target2_net_reward: Optional[float] = None
    break_even_price: Optional[float] = None
    note: str = ""
    estimated: bool = True


class PositionSizingOut(BaseModel):
    symbol: str
    requested_quantity: Optional[int] = None
    risk_quantity: Optional[int] = None
    capital_quantity: Optional[int] = None
    portfolio_quantity: Optional[int] = None
    exposure_quantity: Optional[int] = None
    liquidity_quantity: Optional[int] = None
    event_quantity: Optional[int] = None
    final_quantity: int = 0
    limiting_constraint: Optional[str] = None
    ceilings: List[ConstraintCeilingOut] = Field(default_factory=list)
    capital_required: float = 0.0
    remaining_capital: float = 0.0
    planned_risk: float = 0.0
    estimated_charges: float = 0.0
    estimated_slippage: float = 0.0
    effective_risk: float = 0.0
    risk_pct_of_capital: Optional[float] = None
    net: Optional[NetRiskOut] = None
    approved: bool = False
    explanation: str = ""
    rejection_reason: Optional[str] = None


class RiskCheckOut(BaseModel):
    key: str
    label: str
    passed: bool
    detail: str
    severity: str = "info"


class StressOutcomeOut(BaseModel):
    scenario: str
    adverse_move_pct: float
    exit_price: float
    gross_loss: float
    estimated_net_loss: float
    loss_pct_of_capital: Optional[float] = None
    note: str = ""


class TradeStressOut(BaseModel):
    symbol: str
    quantity: int
    entry_price: float
    stop_loss: float
    planned_risk: float
    outcomes: List[StressOutcomeOut] = Field(default_factory=list)
    disclaimer: str = ""


class RiskAssessmentOut(BaseModel):
    symbol: str
    name: Optional[str] = None
    verdict: Verdict
    verdict_meaning: str
    approved_quantity: int = 0
    requested_quantity: Optional[int] = None
    limiting_constraint: Optional[str] = None
    capital_required: float = 0.0
    planned_risk: float = 0.0
    risk_pct_of_capital: Optional[float] = None
    effective_risk: float = 0.0
    risk_reward: Optional[float] = None
    meets_min_risk_reward: Optional[bool] = None
    checks: List[RiskCheckOut] = Field(default_factory=list)
    blocking_reasons: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    applied_constraints: List[str] = Field(default_factory=list)
    sizing: Optional[PositionSizingOut] = None
    net: Optional[NetRiskOut] = None
    stress: Optional[TradeStressOut] = None
    portfolio_risk_pct_before: Optional[float] = None
    portfolio_risk_pct_after: Optional[float] = None
    remaining_risk_capacity: Optional[float] = None
    drawdown_action: Optional[str] = None
    phase6_decision: Optional[str] = None
    explanation: str = ""
    notice: str = ""
    verdicts: Dict[str, str] = Field(default_factory=dict)


# --------------------------------------------------------------------------- #
# Loss limits, drawdown, allocation, scenarios
# --------------------------------------------------------------------------- #
class LossLimitOut(BaseModel):
    period: str
    window_start: date
    window_end: date
    realized_pnl: float
    unrealized_pnl: Optional[float] = None
    loss_so_far: float
    limit_amount: float
    utilization_pct: float
    remaining_capacity: float
    state: str
    includes_unrealized: bool
    blocks_new_positions: bool
    reason: str


class DrawdownOut(BaseModel):
    initial_capital: Optional[float] = None
    current_equity: Optional[float] = None
    peak_equity: Optional[float] = None
    drawdown_amount: float
    drawdown_pct: float
    max_drawdown_pct: float
    recovered: bool
    action: RiskAction
    risk_factor: float
    blocks_new_positions: bool
    reason: str
    data_available: bool
    note: str = ""


class AllocationOut(BaseModel):
    symbol: str
    approved: bool
    quantity: int = 0
    capital_allocated: float = 0.0
    planned_risk: float = 0.0
    limiting_constraint: Optional[str] = None
    rank: Optional[int] = None
    reason: str = ""


class CapitalAllocationOut(BaseModel):
    allocations: List[AllocationOut] = Field(default_factory=list)
    total_allocated: float = 0.0
    cash_retained: float = 0.0
    positions_opened: int = 0
    risk_budget_before: float = 0.0
    risk_budget_after: float = 0.0
    notes: List[str] = Field(default_factory=list)
    explanation: str = ""


class AllocationIn(BaseModel):
    proposals: List[ProposalIn] = Field(..., min_length=1, max_length=20)


class PortfolioStressScenarioOut(BaseModel):
    name: str
    description: str
    total_loss: float
    loss_pct_of_capital: float
    resulting_equity: float
    affected_positions: int
    note: str = ""


class PortfolioStressOut(BaseModel):
    total_capital: float
    scenarios: List[PortfolioStressScenarioOut] = Field(default_factory=list)
    disclaimer: str = ""
    limitations: List[str] = Field(default_factory=list)


class RiskCapabilitiesOut(BaseModel):
    verdicts: Dict[str, str] = Field(default_factory=dict)
    presets: List[str] = Field(default_factory=list)
    risk_actions: List[str] = Field(default_factory=list)
    sizing_constraints: List[str] = Field(default_factory=list)
    default_stress_levels: Dict[str, float] = Field(default_factory=dict)
    charge_rates: Dict[str, float] = Field(default_factory=dict)
    charges_note: str = ""
    tools: List[str] = Field(default_factory=list)
    not_implemented: List[str] = Field(default_factory=list)
    persistence_available: bool = False
    note: str = ""
