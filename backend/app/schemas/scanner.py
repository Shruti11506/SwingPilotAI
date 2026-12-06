"""Request and response models for the universe and scanner APIs.

These schemas are the contract the future orchestrator will call against:
structured in, structured out, no prose parsing required.
"""

from datetime import date, datetime
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator

MarkValue = Literal["interested", "watch", "rejected"]


# --- universe ---------------------------------------------------------------
class UniverseOption(BaseModel):
    key: str
    name: str
    source: str
    refreshable: bool
    note: Optional[str] = None


class UnsupportedUniverse(BaseModel):
    key: str
    name: str
    reason: str


class UniverseList(BaseModel):
    available: List[UniverseOption]
    unsupported: List[UnsupportedUniverse]


class StockInfo(BaseModel):
    symbol: str
    name: Optional[str] = None
    industry: Optional[str] = None
    isin: Optional[str] = None
    exchange: str = "NSE"


class UniverseDetail(BaseModel):
    key: str
    name: str
    source: str
    as_of: Optional[date] = None
    is_fallback: bool
    size: int
    constituents: List[StockInfo] = Field(default_factory=list)
    note: Optional[str] = None


class WatchlistInfo(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    symbols: List[str] = Field(default_factory=list)
    created_at: Optional[datetime] = None


class CreateWatchlist(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    description: Optional[str] = None


class AddSymbol(BaseModel):
    symbol: str = Field(min_length=1, max_length=32)
    note: Optional[str] = None

    @field_validator("symbol")
    @classmethod
    def _upper(cls, v: str) -> str:
        return v.strip().upper()


class SetMark(BaseModel):
    symbol: str = Field(min_length=1, max_length=32)
    mark: MarkValue
    note: Optional[str] = None

    @field_validator("symbol")
    @classmethod
    def _upper(cls, v: str) -> str:
        return v.strip().upper()


# --- scanner ----------------------------------------------------------------
class EligibilityOverrides(BaseModel):
    """Any field left unset keeps the documented default."""

    min_price: Optional[float] = Field(None, ge=0)
    max_price: Optional[float] = Field(None, ge=0)
    min_avg_volume: Optional[float] = Field(None, ge=0)
    min_avg_traded_value: Optional[float] = Field(None, ge=0)
    min_bars: Optional[int] = Field(None, ge=2, le=2000)
    max_atr_pct: Optional[float] = Field(None, ge=0, le=100)
    min_atr_pct: Optional[float] = Field(None, ge=0, le=100)
    max_staleness_days: Optional[int] = Field(None, ge=0, le=365)
    exclude_penny_stocks: Optional[bool] = None


class CustomCriteriaIn(BaseModel):
    price_above_ema20: Optional[bool] = None
    price_above_ema50: Optional[bool] = None
    ema20_above_ema50: Optional[bool] = None
    rsi_min: Optional[float] = Field(None, ge=0, le=100)
    rsi_max: Optional[float] = Field(None, ge=0, le=100)
    relative_strength_min: Optional[float] = None
    relative_volume_min: Optional[float] = Field(None, ge=0)
    atr_pct_max: Optional[float] = Field(None, ge=0, le=100)
    within_pct_of_52w_high: Optional[float] = Field(None, ge=0, le=100)
    min_traded_value: Optional[float] = Field(None, ge=0)
    trend_in: Optional[List[str]] = None


class ScanRequest(BaseModel):
    """The structured call an agent or the UI makes."""

    universe: str = "nifty100"
    profile: str = "momentum_breakout"
    watchlist_id: Optional[int] = None
    limit: int = Field(50, ge=1, le=200)
    eligibility: Optional[EligibilityOverrides] = None
    custom: Optional[CustomCriteriaIn] = None
    persist: bool = True


class ProfileCriterion(BaseModel):
    key: str
    label: str
    required: bool


class ProfileInfo(BaseModel):
    key: str
    name: str
    description: str
    caveat: str
    criteria: List[ProfileCriterion] = Field(default_factory=list)
    weights: Dict[str, float] = Field(default_factory=dict)


class CriterionOutcomeInfo(BaseModel):
    key: str
    label: str
    passed: Optional[bool] = None
    detail: str
    required: bool


class ComponentScoreInfo(BaseModel):
    key: str
    label: str
    value: Optional[float] = None
    weight: float
    contribution: Optional[float] = None
    detail: str


class ScoreInfo(BaseModel):
    total: Optional[float] = None
    components: List[ComponentScoreInfo] = Field(default_factory=list)
    positives: List[str] = Field(default_factory=list)
    concerns: List[str] = Field(default_factory=list)
    data_quality: float = 1.0
    coverage: float = 0.0
    disclaimer: str


class MetricsInfo(BaseModel):
    symbol: str
    name: str
    price: Optional[float] = None
    previous_close: Optional[float] = None
    change_pct: Optional[float] = None
    returns: Dict[str, Optional[float]] = Field(default_factory=dict)
    ema20: Optional[float] = None
    ema50: Optional[float] = None
    ema200: Optional[float] = None
    trend: Optional[str] = None
    trend_label: Optional[str] = None
    trend_score: Optional[float] = None
    structure: Optional[str] = None
    ema_aligned: Optional[bool] = None
    above_ema20: Optional[bool] = None
    above_ema50: Optional[bool] = None
    above_ema200: Optional[bool] = None
    rsi14: Optional[float] = None
    momentum_pct: Optional[float] = None
    atr14: Optional[float] = None
    atr_pct: Optional[float] = None
    hist_vol_pct: Optional[float] = None
    daily_range_pct: Optional[float] = None
    volume: Optional[float] = None
    avg_volume20: Optional[float] = None
    relative_volume: Optional[float] = None
    avg_traded_value20: Optional[float] = None
    relative_strength: Dict[str, Optional[float]] = Field(default_factory=dict)
    high_52w: Optional[float] = None
    low_52w: Optional[float] = None
    pct_from_52w_high: Optional[float] = None
    nearest_resistance: Optional[float] = None
    nearest_support: Optional[float] = None
    distance_to_resistance_pct: Optional[float] = None
    distance_to_support_pct: Optional[float] = None
    pullback_from_recent_high_pct: Optional[float] = None
    as_of: Optional[date] = None
    bars_available: int = 0
    source: Optional[str] = None
    missing: List[str] = Field(default_factory=list)


class CandidateInfo(BaseModel):
    rank: Optional[int] = None
    symbol: str
    name: str
    score: ScoreInfo
    metrics: MetricsInfo
    criteria: List[CriterionOutcomeInfo] = Field(default_factory=list)
    mark: Optional[MarkValue] = None


class RejectionInfo(BaseModel):
    symbol: str
    name: str
    stage: str
    code: str
    reason: str
    details: List[str] = Field(default_factory=list)


class ScanResponse(BaseModel):
    scan_id: Optional[int] = None
    status: Literal["completed", "partial", "failed"]
    profile_key: str
    profile_name: str
    universe_key: str
    universe_name: str
    started_at: datetime
    finished_at: datetime
    duration_ms: int
    evaluated: int
    passed: int
    rejected: int
    candidates: List[CandidateInfo] = Field(default_factory=list)
    rejections: List[RejectionInfo] = Field(default_factory=list)
    data_as_of: Optional[date] = None
    source: Optional[str] = None
    source_note: Optional[str] = None
    delayed: bool = True
    coverage_pct: Optional[float] = None
    failed_symbols: List[str] = Field(default_factory=list)
    provider_errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    config: Dict = Field(default_factory=dict)
    score_disclaimer: str


class ScanHistoryEntry(BaseModel):
    id: int
    started_at: datetime
    duration_ms: int
    status: str
    profile_key: str
    universe_key: str
    evaluated: int
    passed: int
    rejected: int
    data_as_of: Optional[date] = None
