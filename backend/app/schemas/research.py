"""Schemas for the Phase 5 fundamental, news and research APIs (step 9).

Structured responses, as the brief requires: the fields an agent or the UI
relies on are typed, and every section carries its own sources, timestamps,
errors, missing fields and limitations rather than leaving a caller to guess
why something is blank.
"""

from datetime import date, datetime
from typing import Any, Dict, List, Literal, Optional, Tuple

from pydantic import BaseModel, Field

PeriodKind = Literal["annual", "quarterly", "trailing"]
Severity = Literal["HIGH", "MEDIUM", "LOW"]
Sentiment = Literal["POSITIVE", "NEGATIVE", "NEUTRAL", "MIXED"]
Impact = Literal["HIGH", "MEDIUM", "LOW"]


# --------------------------------------------------------------------------- #
# Shared
# --------------------------------------------------------------------------- #
class FreshnessOut(BaseModel):
    retrieved_at: datetime
    data_timestamp: Optional[datetime] = None
    reporting_period: Optional[str] = None
    label: Optional[str] = None


class MetricOut(BaseModel):
    key: str
    label: str
    value: Optional[float] = None
    unit: str = ""
    period: Optional[str] = None
    reason: Optional[str] = None
    direction: Optional[str] = None
    inputs: Dict[str, float] = Field(default_factory=dict)


class ProviderHealthOut(BaseModel):
    key: str
    label: str
    kind: str
    enabled: bool
    configured: bool
    status: str
    note: str = ""
    last_ok_at: Optional[datetime] = None
    last_error: Optional[str] = None
    calls: int = 0
    failures: int = 0
    rate_limited: int = 0


class ProvidersOut(BaseModel):
    providers: List[ProviderHealthOut] = Field(default_factory=list)
    unsupported_metrics: Dict[str, str] = Field(default_factory=dict)
    unsupported_events: Dict[str, str] = Field(default_factory=dict)
    ai: Dict[str, Any] = Field(default_factory=dict)
    note: str = ""


# --------------------------------------------------------------------------- #
# Company profile and statements
# --------------------------------------------------------------------------- #
class CompanyProfileOut(BaseModel):
    symbol: str
    name: Optional[str] = None
    exchange: Optional[str] = None
    sector: Optional[str] = None
    industry: Optional[str] = None
    currency: Optional[str] = None
    market_cap: Optional[float] = None
    shares_outstanding: Optional[float] = None
    website: Optional[str] = None
    business_summary: Optional[str] = None
    source: str = ""
    retrieved_at: Optional[datetime] = None
    missing: List[str] = Field(default_factory=list)


class StatementPeriodOut(BaseModel):
    end_date: date
    kind: PeriodKind
    label: Optional[str] = None
    values: Dict[str, Optional[float]] = Field(default_factory=dict)
    missing: List[str] = Field(default_factory=list)


class StatementSetOut(BaseModel):
    symbol: str
    kind: PeriodKind
    periods: List[StatementPeriodOut] = Field(default_factory=list)
    source: str = ""
    retrieved_at: Optional[datetime] = None
    coverage_note: Optional[str] = None
    unavailable_reason: Optional[str] = None


class HoldingsOut(BaseModel):
    symbol: str
    insiders_pct: Optional[float] = None
    institutions_pct: Optional[float] = None
    source: str = ""
    retrieved_at: Optional[datetime] = None
    notes: List[str] = Field(default_factory=list)
    unsupported: List[str] = Field(default_factory=list)


class MetricsOut(BaseModel):
    symbol: str
    kind: PeriodKind
    period: Optional[str] = None
    coverage_note: Optional[str] = None
    source: str = ""
    freshness: Optional[FreshnessOut] = None
    metrics: Dict[str, MetricOut] = Field(default_factory=dict)
    growth: Dict[str, MetricOut] = Field(default_factory=dict)
    ratio_series: Dict[str, List[Tuple[str, Optional[float]]]] = Field(default_factory=dict)
    statement_series: Dict[str, List[Tuple[str, Optional[float]]]] = Field(default_factory=dict)
    unavailable_reason: Optional[str] = None


# --------------------------------------------------------------------------- #
# Trends, quality, red flags, valuation
# --------------------------------------------------------------------------- #
class TrendFindingOut(BaseModel):
    key: str
    label: str
    direction: str
    strength: Optional[str] = None
    periods_used: int = 0
    evidence: List[Tuple[str, Optional[float]]] = Field(default_factory=list)
    explanation: str = ""
    confidence: str = "low"
    unit: str = ""


class TrendsOut(BaseModel):
    symbol: str
    kind: PeriodKind
    findings: List[TrendFindingOut] = Field(default_factory=list)
    summary: Dict[str, int] = Field(default_factory=dict)
    narrative: str = ""
    coverage_note: Optional[str] = None


class SignalOut(BaseModel):
    key: str
    label: str
    score: Optional[float] = None
    detail: str = ""
    value: Optional[float] = None
    unit: str = ""


class QualityComponentOut(BaseModel):
    key: str
    label: str
    score: Optional[float] = None
    weight: float
    detail: str = ""
    signals: List[SignalOut] = Field(default_factory=list)


class QualityOut(BaseModel):
    symbol: str
    score: Optional[float] = None
    band: str
    components: List[QualityComponentOut] = Field(default_factory=list)
    positives: List[str] = Field(default_factory=list)
    negatives: List[str] = Field(default_factory=list)
    missing_data: List[str] = Field(default_factory=list)
    explanation: str = ""
    coverage: float = 0.0
    confidence: str = "low"
    weights: Dict[str, float] = Field(default_factory=dict)
    disclaimer: str = ""
    period_label: Optional[str] = None
    statement_kind: Optional[str] = None
    narrative: str = ""


class RedFlagOut(BaseModel):
    key: str
    label: str
    severity: Severity
    explanation: str
    period: Optional[str] = None
    metrics: Dict[str, Optional[float]] = Field(default_factory=dict)
    confidence: str = "medium"
    data_limitations: Optional[str] = None


class SkippedCheckOut(BaseModel):
    key: str
    label: str
    reason: str


class RedFlagsOut(BaseModel):
    symbol: str
    flags: List[RedFlagOut] = Field(default_factory=list)
    checks_performed: List[str] = Field(default_factory=list)
    checks_skipped: List[SkippedCheckOut] = Field(default_factory=list)
    counts: Dict[str, int] = Field(default_factory=dict)
    highest_severity: Optional[Severity] = None
    summary: str = ""
    statement_kind: Optional[str] = None
    period_label: Optional[str] = None
    narrative: str = ""


class ValuationMultipleOut(BaseModel):
    key: str
    label: str
    value: Optional[float] = None
    band: Optional[str] = None
    basis: Optional[str] = None
    reason: Optional[str] = None
    inputs: Dict[str, float] = Field(default_factory=dict)


class PeerComparisonOut(BaseModel):
    key: str
    label: str
    subject: Optional[float] = None
    peer_median: Optional[float] = None
    peer_count: int = 0
    position: Optional[str] = None
    reason: Optional[str] = None
    peers_used: List[str] = Field(default_factory=list)


class HistoricalValuationOut(BaseModel):
    key: str
    label: str
    samples: List[Tuple[str, Optional[float]]] = Field(default_factory=list)
    current: Optional[float] = None
    sample_median: Optional[float] = None
    position: Optional[str] = None
    reason: Optional[str] = None
    limitation: Optional[str] = None


class ValuationOut(BaseModel):
    symbol: str
    multiples: List[ValuationMultipleOut] = Field(default_factory=list)
    market_cap: Optional[float] = None
    market_cap_band: Optional[str] = None
    peers: List[PeerComparisonOut] = Field(default_factory=list)
    historical: List[HistoricalValuationOut] = Field(default_factory=list)
    risks: List[str] = Field(default_factory=list)
    observations: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    summary: str = ""
    source: Optional[str] = None
    narrative: str = ""


# --------------------------------------------------------------------------- #
# News
# --------------------------------------------------------------------------- #
class NewsArticleOut(BaseModel):
    id: str
    title: str
    url: Optional[str] = None
    provider_name: Optional[str] = None
    summary: Optional[str] = None
    published_at: Optional[datetime] = None
    retrieved_at: Optional[datetime] = None
    source_tier: str = "aggregator"
    content_type: Optional[str] = None
    tickers: List[str] = Field(default_factory=list)
    source: str = ""
    age_hours: Optional[float] = None


class ClassificationOut(BaseModel):
    category: str
    label: str
    confidence: str = "medium"
    score: float = 0.0
    runner_up: Optional[str] = None
    runner_up_score: float = 0.0
    matched: List[str] = Field(default_factory=list)
    detail: str = ""


class AmountOut(BaseModel):
    text: str
    value: Optional[float] = None
    currency: str = "INR"
    convertible: bool = True
    reason: Optional[str] = None


class MaterialityOut(BaseModel):
    amount: Optional[float] = None
    currency: str = "INR"
    revenue_share_pct: Optional[float] = None
    market_cap_share_pct: Optional[float] = None
    execution_years: Optional[float] = None
    annualised_revenue_share_pct: Optional[float] = None
    band: Optional[str] = None
    reason: Optional[str] = None
    detail: str = ""


class MarketReactionOut(BaseModel):
    measured: bool = False
    move_pct: Optional[float] = None
    sessions: Optional[int] = None
    already_reacted: Optional[bool] = None
    reason: Optional[str] = None
    detail: str = ""


class NewsAnalysisOut(BaseModel):
    article: NewsArticleOut
    classification: ClassificationOut
    sentiment: Sentiment = "NEUTRAL"
    impact: Impact = "LOW"
    horizon: str = "MEDIUM-TERM"
    catalyst_or_risk: str = "neither"
    company_relevance: str = "unclear"
    confidence: str = "low"
    source_reliability: str = ""
    explanation: str = ""
    amounts: List[AmountOut] = Field(default_factory=list)
    materiality: MaterialityOut = Field(default_factory=MaterialityOut)
    market_reaction: MarketReactionOut = Field(default_factory=MarketReactionOut)
    direction_cues: Dict[str, List[str]] = Field(default_factory=dict)


class EventGroupOut(BaseModel):
    key: str
    representative: NewsAnalysisOut
    source_count: int = 1
    corroborated: bool = False
    best_tier: str = "unverified"
    attribution: Dict[str, str] = Field(default_factory=dict)
    reasons: List[str] = Field(default_factory=list)
    summary: str = ""
    members: List[NewsArticleOut] = Field(default_factory=list)


class NewsOut(BaseModel):
    symbol: str
    events: List[EventGroupOut] = Field(default_factory=list)
    article_count: int = 0
    unique_events: int = 0
    duplicates_removed: int = 0
    sentiment_counts: Dict[str, int] = Field(default_factory=dict)
    impact_counts: Dict[str, int] = Field(default_factory=dict)
    providers_tried: List[str] = Field(default_factory=list)
    providers_failed: Dict[str, str] = Field(default_factory=dict)
    source: str = ""
    retrieved_at: Optional[datetime] = None
    unavailable_reason: Optional[str] = None
    dedupe_note: str = ""
    narrative: str = ""


# --------------------------------------------------------------------------- #
# Corporate events
# --------------------------------------------------------------------------- #
class CorporateEventOut(BaseModel):
    kind: str
    event_date: Optional[date] = None
    title: str
    status: str = "confirmed"
    detail: Optional[str] = None
    amount: Optional[float] = None
    source: str = ""


class AssessedEventOut(BaseModel):
    event: CorporateEventOut
    importance: Severity = "LOW"
    days_away: Optional[int] = None
    timing: str = ""
    potential_catalyst: Optional[str] = None
    potential_risk: Optional[str] = None
    note: str = ""


class EventsOut(BaseModel):
    symbol: str
    upcoming: List[AssessedEventOut] = Field(default_factory=list)
    past: List[AssessedEventOut] = Field(default_factory=list)
    unsupported: Dict[str, str] = Field(default_factory=dict)
    errors: Dict[str, str] = Field(default_factory=dict)
    source: Optional[str] = None
    retrieved_at: Optional[datetime] = None
    summary: str = ""
    unavailable_reason: Optional[str] = None
    event_risk_within_days: Optional[int] = None
    news_derived: List[Dict[str, str]] = Field(default_factory=list)


# --------------------------------------------------------------------------- #
# Combined intelligence
# --------------------------------------------------------------------------- #
class TechnicalViewOut(BaseModel):
    status: Optional[str] = None
    trend: Optional[str] = None
    momentum: Optional[str] = None
    volume: Optional[str] = None
    structure: Optional[str] = None
    volatility: Optional[str] = None
    support: List[float] = Field(default_factory=list)
    resistance: List[float] = Field(default_factory=list)
    score: Optional[float] = None
    score_band: Optional[str] = None
    setup_conclusion: Optional[str] = None
    valid_setups: List[str] = Field(default_factory=list)
    entry_context: List[str] = Field(default_factory=list)
    invalidation: List[str] = Field(default_factory=list)
    cannot_calculate: List[str] = Field(default_factory=list)
    as_of: Optional[str] = None
    unavailable_reason: Optional[str] = None


class FundamentalViewOut(BaseModel):
    quality_score: Optional[float] = None
    quality_band: Optional[str] = None
    revenue_growth: Optional[float] = None
    profit_growth: Optional[float] = None
    operating_margin: Optional[float] = None
    net_margin: Optional[float] = None
    roe: Optional[float] = None
    roce: Optional[float] = None
    debt_to_equity: Optional[float] = None
    cash_conversion: Optional[float] = None
    valuation_summary: Optional[str] = None
    red_flag_counts: Dict[str, int] = Field(default_factory=dict)
    high_severity_flags: List[str] = Field(default_factory=list)
    period_label: Optional[str] = None
    statement_kind: Optional[str] = None
    missing: List[str] = Field(default_factory=list)
    unavailable_reason: Optional[str] = None


class NewsViewOut(BaseModel):
    event_count: int = 0
    article_count: int = 0
    sentiment_counts: Dict[str, int] = Field(default_factory=dict)
    impact_counts: Dict[str, int] = Field(default_factory=dict)
    positive_catalysts: List[str] = Field(default_factory=list)
    negative_catalysts: List[str] = Field(default_factory=list)
    high_impact: List[str] = Field(default_factory=list)
    upcoming_events: List[str] = Field(default_factory=list)
    event_risk_within_days: Optional[int] = None
    unavailable_reason: Optional[str] = None
    note: Optional[str] = None


class AlignmentOut(BaseModel):
    key: str
    kind: str
    headline: str
    detail: str
    views: List[str] = Field(default_factory=list)


class CombinedOut(BaseModel):
    symbol: str
    name: Optional[str] = None
    technical: TechnicalViewOut = Field(default_factory=TechnicalViewOut)
    fundamental: FundamentalViewOut = Field(default_factory=FundamentalViewOut)
    news: NewsViewOut = Field(default_factory=NewsViewOut)
    alignments: List[AlignmentOut] = Field(default_factory=list)
    data_gaps: List[str] = Field(default_factory=list)
    generated_at: Optional[datetime] = None
    notice: str = ""
    narrative: str = ""


# --------------------------------------------------------------------------- #
# Research report
# --------------------------------------------------------------------------- #
class CompanyOverviewOut(BaseModel):
    symbol: str
    name: Optional[str] = None
    exchange: Optional[str] = None
    sector: Optional[str] = None
    industry: Optional[str] = None
    market_cap: Optional[float] = None
    market_cap_band: Optional[str] = None
    currency: Optional[str] = None
    business_summary: Optional[str] = None
    retrieved_at: Optional[datetime] = None
    missing: List[str] = Field(default_factory=list)


class RiskOverviewOut(BaseModel):
    financial: List[str] = Field(default_factory=list)
    valuation: List[str] = Field(default_factory=list)
    technical: List[str] = Field(default_factory=list)
    news: List[str] = Field(default_factory=list)
    data: List[str] = Field(default_factory=list)
    total: int = 0


class DataQualityOut(BaseModel):
    sources: List[str] = Field(default_factory=list)
    freshness: Dict[str, str] = Field(default_factory=dict)
    statement_periods: Optional[str] = None
    coverage_notes: List[str] = Field(default_factory=list)
    unsupported: Dict[str, str] = Field(default_factory=dict)
    provider_errors: Dict[str, str] = Field(default_factory=dict)
    verdict: str = "thin"
    detail: str = ""


class ConclusionOut(BaseModel):
    overall_assessment: str = ""
    strengths: List[str] = Field(default_factory=list)
    weaknesses: List[str] = Field(default_factory=list)
    risks: List[str] = Field(default_factory=list)
    catalysts: List[str] = Field(default_factory=list)
    needs_investigation: List[str] = Field(default_factory=list)
    missing_information: List[str] = Field(default_factory=list)
    data_quality: str = ""
    ai_summary: Optional[str] = None
    ai_status: str = ""


class ResearchReportOut(BaseModel):
    symbol: str
    generated_at: Optional[datetime] = None
    company: CompanyOverviewOut
    fundamental_summary: str = ""
    technical_summary: str = ""
    news_summary: str = ""
    trend_summary: str = ""
    quality: Optional[QualityOut] = None
    red_flags: Optional[RedFlagsOut] = None
    valuation: Optional[ValuationOut] = None
    events: Optional[EventsOut] = None
    combined: Optional[CombinedOut] = None
    news_events: List[Dict[str, Any]] = Field(default_factory=list)
    holdings: Optional[HoldingsOut] = None
    risks: RiskOverviewOut = Field(default_factory=RiskOverviewOut)
    data_quality: DataQualityOut = Field(default_factory=DataQualityOut)
    conclusion: ConclusionOut = Field(default_factory=ConclusionOut)
    notice: str = ""


# --------------------------------------------------------------------------- #
# Comparison
# --------------------------------------------------------------------------- #
class ComparisonCellOut(BaseModel):
    symbol: str
    value: Optional[float] = None
    rank: Optional[int] = None
    reason: Optional[str] = None


class ComparisonRowOut(BaseModel):
    key: str
    label: str
    unit: str
    higher_is_better: bool
    cells: List[ComparisonCellOut] = Field(default_factory=list)
    unranked: Dict[str, str] = Field(default_factory=dict)
    best: Optional[str] = None


class ComparisonOut(BaseModel):
    symbols: List[str] = Field(default_factory=list)
    rows: List[ComparisonRowOut] = Field(default_factory=list)
    names: Dict[str, str] = Field(default_factory=dict)
    red_flags: Dict[str, Dict[str, int]] = Field(default_factory=dict)
    errors: Dict[str, str] = Field(default_factory=dict)
    notes: List[str] = Field(default_factory=list)
    disclaimer: str = ""
