"""Pydantic schemas for the Phase 8 portfolio API.

Money crosses the wire as float (two-paisa precision), converted from the
engine's Decimal in the converter layer. A value that is unknown (no price) is
null, never zero.
"""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


# --------------------------- inputs --------------------------------------- #
class DepositIn(BaseModel):
    amount: float = Field(..., gt=0)
    note: str = ""
    idempotency_key: Optional[str] = None


class WithdrawIn(DepositIn):
    pass


class OpenManualIn(BaseModel):
    symbol: str
    quantity: int = Field(..., gt=0)
    entry_price: float = Field(..., gt=0)
    stop_loss: Optional[float] = Field(None, gt=0)
    target1: Optional[float] = Field(None, gt=0)
    target2: Optional[float] = Field(None, gt=0)
    sector: Optional[str] = None
    name: Optional[str] = None
    exchange: str = "NSE"
    direction: str = Field("long", pattern="^(long|short)$")
    thesis: str = ""
    entry_rationale: str = ""
    setup_type: str = ""
    notes: str = ""
    idempotency_key: Optional[str] = None


class OpenFromPlanIn(BaseModel):
    symbol: str
    actual_entry_price: float = Field(..., gt=0)
    quantity: int = Field(..., gt=0)
    confirm: bool = False
    actual_stop: Optional[float] = Field(None, gt=0)
    notes: str = ""
    refresh: bool = False
    idempotency_key: Optional[str] = None


class AddIn(BaseModel):
    quantity: int = Field(..., gt=0)
    entry_price: float = Field(..., gt=0)
    override_risk: bool = False
    idempotency_key: Optional[str] = None


class ExitIn(BaseModel):
    quantity: int = Field(..., gt=0)
    exit_price: float = Field(..., gt=0)
    reason: str = "manual"
    note: str = ""
    idempotency_key: Optional[str] = None


class StopUpdateIn(BaseModel):
    new_stop: float = Field(..., gt=0)
    reason: str = "user update"


class TargetUpdateIn(BaseModel):
    target1: Optional[float] = Field(None, gt=0)
    target2: Optional[float] = Field(None, gt=0)
    reason: str = "user update"


class JournalIn(BaseModel):
    thesis: Optional[str] = None
    entry_reason: Optional[str] = None
    exit_rationale: Optional[str] = None
    strategy: Optional[str] = None
    setup_type: Optional[str] = None
    market_conditions: Optional[str] = None
    mistakes: Optional[str] = None
    lessons: Optional[str] = None
    emotional_notes: Optional[str] = None
    tags: Optional[List[str]] = None


# --------------------------- outputs -------------------------------------- #
class CapitalSummaryOut(BaseModel):
    net_contributed: float
    deposits: float
    withdrawals: float
    available_cash: float
    invested_capital: float
    reserved_capital: float
    realized_pnl: float
    unrealized_pnl: Optional[float]
    open_market_value: Optional[float]
    total_equity: Optional[float]
    total_charges: float
    capital_utilization_pct: Optional[float]
    prices_missing: List[str]
    note: str = ""


class PositionOut(BaseModel):
    position_id: Optional[int]
    symbol: str
    name: Optional[str]
    exchange: str
    sector: Optional[str]
    direction: str
    status: str
    source: str
    total_bought: int
    remaining_quantity: int
    quantity_exited: int
    average_entry_price: Optional[float]
    invested_amount: float
    current_price: Optional[float]
    market_value: Optional[float]
    unrealized_pnl: Optional[float]
    realized_pnl: float
    return_pct: Optional[float]
    stop_loss: Optional[float]
    original_stop: Optional[float]
    target1: Optional[float]
    target2: Optional[float]
    risk_per_share: Optional[float]
    total_remaining_risk: Optional[float]
    stop_breached: Optional[bool]
    holding_days: Optional[int]
    price_stale: bool
    price_as_of: Optional[str]
    price_source: Optional[str]
    setup_type: str = ""
    opened_at: Optional[str] = None


class PerformanceOut(BaseModel):
    closed_trades: int
    has_history: bool
    low_confidence: bool
    realized_pnl: float
    gross_profit: float
    gross_loss: float
    winning_trades: int
    losing_trades: int
    break_even_trades: int
    win_rate_pct: Optional[float]
    loss_rate_pct: Optional[float]
    profit_factor: Optional[float]
    average_win: Optional[float]
    average_loss: Optional[float]
    average_return_per_trade: Optional[float]
    best_trade: Optional[float]
    worst_trade: Optional[float]
    longest_winning_streak: int
    longest_losing_streak: int
    average_holding_days: Optional[float]
    monthly: List[dict]
    formula_notes: dict
    note: str = ""


class OverviewOut(BaseModel):
    persistence_available: bool
    note: str
    account: CapitalSummaryOut
    open_count: int
    closed_count: int
    open_positions: List[PositionOut]
    performance: PerformanceOut


class LedgerEntryOut(BaseModel):
    kind: str
    amount: float
    cash_delta: float
    at: str
    symbol: Optional[str]
    position_id: Optional[int]
    reason: str
    note: str
    idempotency_key: str


class LedgerPageOut(BaseModel):
    entries: List[LedgerEntryOut]
    total: int
    limit: int
    offset: int


class TransitionOut(BaseModel):
    previous: str
    new: str
    at: str
    reason: str
    related_transaction: Optional[str]
    price: Optional[float]


class LevelChangeOut(BaseModel):
    label: Optional[str] = None
    previous_level: Optional[float]
    new_level: Optional[float]
    at: str
    reason: str
    source: str


class JournalOut(BaseModel):
    thesis: str = ""
    entry_reason: str = ""
    exit_rationale: str = ""
    strategy: str = ""
    setup_type: str = ""
    market_conditions: str = ""
    mistakes: str = ""
    lessons: str = ""
    emotional_notes: str = ""
    tags: List[str] = Field(default_factory=list)


class PositionDetailOut(BaseModel):
    position: PositionOut
    valuation: dict
    events: List[TransitionOut]
    stop_history: List[LevelChangeOut]
    target_history: List[LevelChangeOut]
    journal: JournalOut


class RiskVerdictOut(BaseModel):
    verdict: str
    approved_quantity: int
    limiting_constraint: Optional[str]
    blocking_reasons: List[str]
    meaning: str = ""
    notice: str = ""


class OpenResultOut(BaseModel):
    position_id: int
    recorded_as: str
    position: PositionOut
    risk: Optional[RiskVerdictOut]
    risk_is_advisory: bool = False
    deviations: List[str] = Field(default_factory=list)
    planned_entry: Optional[float] = None
    risk_overridden: bool = False


class ExitResultOut(BaseModel):
    position_id: int
    realized_pnl: float
    new_status: str
    position: PositionOut


class DiscrepancyOut(BaseModel):
    code: str
    detail: str
    expected: Optional[float] = None
    actual: Optional[float] = None


class ReconciliationOut(BaseModel):
    ok: bool
    ledger_cash: float
    implied_cash: float
    cash_difference: float
    discrepancies: List[DiscrepancyOut]
    checks_run: List[str]


class EquityPointOut(BaseModel):
    at: str
    equity: float
    cash: float
    invested: float
    realized_pnl: float
    unrealized_pnl: Optional[float]


class CapabilitiesOut(BaseModel):
    lifecycle_states: List[str]
    ledger_kinds: List[str]
    exit_reasons: List[str]
    persistence_available: bool
    not_implemented: List[str]
    note: str
