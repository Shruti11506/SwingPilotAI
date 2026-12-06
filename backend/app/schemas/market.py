"""Response models for Market Intelligence.

Optional fields are optional on purpose: null means "not available", which is
different from zero, and the frontend renders the two differently.
"""

from datetime import date, datetime
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field

DataState = Literal["ok", "stale", "unavailable"]


class SourceInfo(BaseModel):
    name: str
    note: str
    delayed: bool = True
    fetched_at: Optional[datetime] = None
    as_of: Optional[date] = Field(None, description="Date of the newest bar; never 'now'")
    as_of_note: Optional[str] = None
    state: DataState = "ok"
    coverage_pct: Optional[float] = None
    failed_symbols: List[str] = Field(default_factory=list)


class CandlePoint(BaseModel):
    d: date
    o: float
    h: float
    l: float
    c: float
    v: Optional[float] = None


class EmaValues(BaseModel):
    ema20: Optional[float] = None
    ema50: Optional[float] = None
    ema200: Optional[float] = None


class TrendInfo(BaseModel):
    classification: str
    label: str
    score: float
    structure: Optional[str] = None
    momentum_pct: Optional[float] = None
    emas: EmaValues
    evidence: List[str] = Field(default_factory=list)
    insufficient_data: bool = False


class IndexSummary(BaseModel):
    key: str
    name: str
    symbol: str
    available: bool = True
    unavailable_reason: Optional[str] = None
    last_close: Optional[float] = None
    previous_close: Optional[float] = None
    change: Optional[float] = None
    change_pct: Optional[float] = None
    day_high: Optional[float] = None
    day_low: Optional[float] = None
    as_of: Optional[date] = None
    trend: Optional[TrendInfo] = None
    weekly_trend: Optional[TrendInfo] = None
    history: List[CandlePoint] = Field(default_factory=list)
    weekly_history: List[CandlePoint] = Field(default_factory=list)


class BreadthInfo(BaseModel):
    advancing: Optional[int] = None
    declining: Optional[int] = None
    unchanged: Optional[int] = None
    advance_decline_ratio: Optional[float] = None
    pct_above_ema: Dict[str, Optional[float]] = Field(default_factory=dict)
    new_52w_highs: Optional[int] = None
    new_52w_lows: Optional[int] = None
    participation: str
    participation_label: str
    score: Optional[float] = None
    universe_name: Optional[str] = None
    universe_size: int = 0
    symbols_with_data: int = 0
    universe_is_fallback: bool = False
    universe_as_of: Optional[date] = None
    unavailable: List[str] = Field(default_factory=list)
    evidence: List[str] = Field(default_factory=list)


class SectorInfo(BaseModel):
    key: str
    name: str
    symbol: str
    available: bool = True
    unavailable_reason: Optional[str] = None
    returns: Dict[str, Optional[float]] = Field(default_factory=dict)
    relative_strength: Dict[str, Optional[float]] = Field(default_factory=dict)
    trend: Optional[str] = None
    trend_label: Optional[str] = None
    momentum_pct: Optional[float] = None
    above_ema50: Optional[bool] = None
    rank: Optional[int] = None
    rotation: Optional[str] = None
    score: Optional[float] = None
    as_of: Optional[date] = None


class SectorsInfo(BaseModel):
    sectors: List[SectorInfo] = Field(default_factory=list)
    leading: List[str] = Field(default_factory=list)
    improving: List[str] = Field(default_factory=list)
    weakening: List[str] = Field(default_factory=list)
    lagging: List[str] = Field(default_factory=list)
    benchmark_name: Optional[str] = None
    participation_score: Optional[float] = None
    evidence: List[str] = Field(default_factory=list)


class VolatilityInfo(BaseModel):
    classification: str
    label: str
    atr_value: Optional[float] = None
    atr_pct: Optional[float] = None
    historical_vol_pct: Optional[float] = None
    percentile: Optional[float] = None
    daily_range_pct: Optional[float] = None
    gap_pct: Optional[float] = None
    vix: Optional[float] = None
    vix_change_pct: Optional[float] = None
    implication: str = ""
    evidence: List[str] = Field(default_factory=list)
    unavailable: List[str] = Field(default_factory=list)


class ZoneInfo(BaseModel):
    lower: float
    upper: float
    mid: float
    touches: int
    kind: str
    distance_pct: Optional[float] = None


class LevelsInfo(BaseModel):
    price: Optional[float] = None
    support: List[ZoneInfo] = Field(default_factory=list)
    resistance: List[ZoneInfo] = Field(default_factory=list)
    breakout_level: Optional[float] = None
    breakdown_level: Optional[float] = None
    evidence: List[str] = Field(default_factory=list)
    unavailable: List[str] = Field(default_factory=list)


class RegimeComponentInfo(BaseModel):
    key: str
    label: str
    score: Optional[float] = None
    weight: float
    detail: str
    available: bool = True


class RegimeInfo(BaseModel):
    classification: str
    label: str
    score: Optional[float] = None
    confidence: float
    components: List[RegimeComponentInfo] = Field(default_factory=list)
    posture: str
    posture_label: str
    posture_detail: str
    volatility_override: bool = False
    evidence: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    weights: Dict[str, float] = Field(default_factory=dict)


class BriefingSectionInfo(BaseModel):
    title: str
    lines: List[str] = Field(default_factory=list)


class BriefingInfo(BaseModel):
    as_of: Optional[str] = None
    headline: str
    sections: List[BriefingSectionInfo] = Field(default_factory=list)
    disclaimer: str


class MarketOverview(BaseModel):
    """Everything the Market Intelligence page needs, in one call."""

    source: SourceInfo
    regime: RegimeInfo
    indices: List[IndexSummary] = Field(default_factory=list)
    breadth: BreadthInfo
    sectors: SectorsInfo
    volatility: VolatilityInfo
    levels: LevelsInfo
    briefing: BriefingInfo
