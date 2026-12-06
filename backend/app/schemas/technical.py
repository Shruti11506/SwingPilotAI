"""Schemas for the Technical Analysis API (section 17)."""

from datetime import date, datetime
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field

Timeframe = Literal["daily", "weekly"]


class DataQualityInfo(BaseModel):
    status: str
    bars_in: int = 0
    bars_out: int = 0
    dropped_invalid: int = 0
    dropped_duplicate: int = 0
    gaps_detected: int = 0
    first_day: Optional[date] = None
    last_day: Optional[date] = None
    age_days: Optional[int] = None
    stale: bool = False
    issues: List[str] = Field(default_factory=list)
    cannot_calculate: List[str] = Field(default_factory=list)


class CandleOut(BaseModel):
    d: date
    o: float
    h: float
    l: float
    c: float
    v: Optional[float] = None


class IndicatorsOut(BaseModel):
    sma20: Optional[float] = None
    sma50: Optional[float] = None
    sma200: Optional[float] = None
    ema20: Optional[float] = None
    ema50: Optional[float] = None
    ema200: Optional[float] = None
    rsi14: Optional[float] = None
    macd_line: Optional[float] = None
    macd_signal: Optional[float] = None
    macd_histogram: Optional[float] = None
    atr14: Optional[float] = None
    atr_pct: Optional[float] = None
    roc10: Optional[float] = None
    bollinger_upper: Optional[float] = None
    bollinger_middle: Optional[float] = None
    bollinger_lower: Optional[float] = None
    bollinger_bandwidth_pct: Optional[float] = None
    adx14: Optional[float] = None
    plus_di: Optional[float] = None
    minus_di: Optional[float] = None
    unavailable: List[str] = Field(default_factory=list)


class ComponentOut(BaseModel):
    key: str
    label: str
    score: Optional[float] = None
    weight: float
    detail: str


class TrendOut(BaseModel):
    classification: str
    label: str
    score: Optional[float] = None
    confidence: float = 0.0
    short_term: Optional[str] = None
    medium_term: Optional[str] = None
    long_term: Optional[str] = None
    emas: Dict[str, Optional[float]] = Field(default_factory=dict)
    smas: Dict[str, Optional[float]] = Field(default_factory=dict)
    slopes: Dict[str, Optional[float]] = Field(default_factory=dict)
    distances: Dict[str, Optional[float]] = Field(default_factory=dict)
    alignment: Optional[str] = None
    adx: Optional[float] = None
    trend_strength: Optional[str] = None
    consistency_pct: Optional[float] = None
    deterioration: List[str] = Field(default_factory=list)
    components: List[ComponentOut] = Field(default_factory=list)
    evidence: List[str] = Field(default_factory=list)
    conflicts: List[str] = Field(default_factory=list)
    unavailable: List[str] = Field(default_factory=list)


class MomentumOut(BaseModel):
    classification: str
    label: str
    score: Optional[float] = None
    rsi14: Optional[float] = None
    rsi_zone: Optional[str] = None
    rsi_interpretation: str = ""
    macd_line: Optional[float] = None
    macd_signal: Optional[float] = None
    macd_histogram: Optional[float] = None
    macd_cross: Optional[str] = None
    histogram_trend: Optional[str] = None
    roc10: Optional[float] = None
    roc20: Optional[float] = None
    acceleration: Optional[str] = None
    consistency_pct: Optional[float] = None
    divergence: Optional[str] = None
    evidence: List[str] = Field(default_factory=list)
    conflicts: List[str] = Field(default_factory=list)
    unavailable: List[str] = Field(default_factory=list)


class VolumeOut(BaseModel):
    classification: str
    label: str
    current: Optional[float] = None
    average20: Optional[float] = None
    average50: Optional[float] = None
    relative: Optional[float] = None
    trend: Optional[str] = None
    price_change_pct: Optional[float] = None
    confirms_price: Optional[bool] = None
    breakout_confirmed: Optional[bool] = None
    divergence: Optional[str] = None
    interpretation: str = ""
    evidence: List[str] = Field(default_factory=list)
    conflicts: List[str] = Field(default_factory=list)
    unavailable: List[str] = Field(default_factory=list)


class SwingPointOut(BaseModel):
    day: date
    price: float
    kind: str


class StructureOut(BaseModel):
    classification: str
    label: str
    confirmed: bool = False
    swing_highs: List[SwingPointOut] = Field(default_factory=list)
    swing_lows: List[SwingPointOut] = Field(default_factory=list)
    higher_highs: Optional[bool] = None
    higher_lows: Optional[bool] = None
    lower_highs: Optional[bool] = None
    lower_lows: Optional[bool] = None
    compression: Optional[bool] = None
    range_high: Optional[float] = None
    range_low: Optional[float] = None
    recent_breakout: bool = False
    recent_breakdown: bool = False
    pullback_pct: Optional[float] = None
    structure_shift: Optional[str] = None
    evidence: List[str] = Field(default_factory=list)
    conflicts: List[str] = Field(default_factory=list)
    unavailable: List[str] = Field(default_factory=list)


class ZoneOut(BaseModel):
    kind: str
    lower: float
    upper: float
    mid: float
    touches: int
    strength: float
    last_touch: Optional[date] = None
    recency_candles: Optional[int] = None
    distance_pct: Optional[float] = None
    reaction_pct: Optional[float] = None
    evidence: str = ""


class LevelsOut(BaseModel):
    price: Optional[float] = None
    support: List[ZoneOut] = Field(default_factory=list)
    resistance: List[ZoneOut] = Field(default_factory=list)
    recent_high: Optional[float] = None
    recent_low: Optional[float] = None
    breakout_level: Optional[float] = None
    breakdown_level: Optional[float] = None
    tolerance_pct: Optional[float] = None
    method: str = ""
    evidence: List[str] = Field(default_factory=list)
    unavailable: List[str] = Field(default_factory=list)


class VolatilityOut(BaseModel):
    classification: str
    label: str
    atr14: Optional[float] = None
    atr_pct: Optional[float] = None
    percentile: Optional[float] = None
    historical_vol_pct: Optional[float] = None
    average_daily_range_pct: Optional[float] = None
    range_state: Optional[str] = None
    gap_pct: Optional[float] = None
    recent_gaps: int = 0
    implication: str = ""
    thresholds: Dict[str, float] = Field(default_factory=dict)
    evidence: List[str] = Field(default_factory=list)
    unavailable: List[str] = Field(default_factory=list)


class SetupOut(BaseModel):
    key: str
    name: str
    status: str
    status_label: str
    valid: bool
    confidence: str
    evidence: List[str] = Field(default_factory=list)
    concerns: List[str] = Field(default_factory=list)
    conditions_to_confirm: List[str] = Field(default_factory=list)
    invalidation: Optional[str] = None


class SetupScanOut(BaseModel):
    setups: List[SetupOut] = Field(default_factory=list)
    conclusion: str
    reasons_no_setup: List[str] = Field(default_factory=list)


class TradeLevelsOut(BaseModel):
    available: bool = False
    setup_key: Optional[str] = None
    entry_zone_low: Optional[float] = None
    entry_zone_high: Optional[float] = None
    entry_trigger: Optional[str] = None
    stop_loss: Optional[float] = None
    stop_basis: Optional[str] = None
    invalidation: Optional[str] = None
    target1: Optional[float] = None
    target1_basis: Optional[str] = None
    target2: Optional[float] = None
    target2_basis: Optional[str] = None
    risk_per_share: Optional[float] = None
    reward_per_share: Optional[float] = None
    risk_reward: Optional[float] = None
    distance_to_entry_pct: Optional[float] = None
    stop_distance_pct: Optional[float] = None
    deterioration: List[str] = Field(default_factory=list)
    refused_because: List[str] = Field(default_factory=list)
    disclaimer: str


class ScoreComponentOut(BaseModel):
    key: str
    label: str
    value: Optional[float] = None
    weight: float
    points: Optional[float] = None
    detail: str


class ScoreOut(BaseModel):
    total: Optional[float] = None
    components: List[ScoreComponentOut] = Field(default_factory=list)
    positives: List[str] = Field(default_factory=list)
    negatives: List[str] = Field(default_factory=list)
    coverage: float = 0.0
    data_quality_factor: float = 1.0
    interpretation: str = ""
    disclaimer: str
    weights: Dict[str, float] = Field(default_factory=dict)


class TechnicalReportOut(BaseModel):
    symbol: str
    name: str
    exchange: str = "NSE"
    timeframe: str = "daily"
    status: str
    price: Optional[float] = None
    previous_close: Optional[float] = None
    change: Optional[float] = None
    change_pct: Optional[float] = None
    returns: Dict[str, Optional[float]] = Field(default_factory=dict)
    source: Optional[str] = None
    delayed: bool = True
    as_of: Optional[date] = None
    fetched_at: Optional[datetime] = None
    age_days: Optional[int] = None
    candles_analysed: int = 0
    data_quality: Optional[DataQualityInfo] = None
    indicators: Optional[IndicatorsOut] = None
    trend: Optional[TrendOut] = None
    momentum: Optional[MomentumOut] = None
    volume: Optional[VolumeOut] = None
    structure: Optional[StructureOut] = None
    levels: Optional[LevelsOut] = None
    volatility: Optional[VolatilityOut] = None
    setups: Optional[SetupScanOut] = None
    trade_levels: Dict[str, TradeLevelsOut] = Field(default_factory=dict)
    score: Optional[ScoreOut] = None
    relative_strength_1m: Optional[float] = None
    strengths: List[str] = Field(default_factory=list)
    weaknesses: List[str] = Field(default_factory=list)
    cannot_calculate: List[str] = Field(default_factory=list)
    candles: List[CandleOut] = Field(default_factory=list)


class ComparisonRowOut(BaseModel):
    symbol: str
    name: str
    status: str
    price: Optional[float] = None
    change_pct: Optional[float] = None
    trend: Optional[str] = None
    trend_score: Optional[float] = None
    momentum: Optional[str] = None
    structure: Optional[str] = None
    volume: Optional[str] = None
    volatility: Optional[str] = None
    relative_strength_1m: Optional[float] = None
    setup: Optional[str] = None
    score: Optional[float] = None
    candles: int = 0
    data_quality: Optional[str] = None


class ComparisonOut(BaseModel):
    rows: List[ComparisonRowOut] = Field(default_factory=list)
    ranked_by_score: List[str] = Field(default_factory=list)
    summary: List[str] = Field(default_factory=list)
    notes: List[str] = Field(default_factory=list)
    disclaimer: str


class CompareRequest(BaseModel):
    symbols: List[str] = Field(min_length=1, max_length=10)
    timeframe: Timeframe = "daily"
