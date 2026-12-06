/**
 * Types mirroring the Phase 5 backend schemas (app/schemas/research.py).
 *
 * `null` means the backend could not produce the figure and always arrives with
 * a `reason`. The UI renders that reason; it never substitutes a zero.
 */

export type PeriodKind = 'annual' | 'quarterly' | 'trailing'
export type Severity = 'HIGH' | 'MEDIUM' | 'LOW'
export type Sentiment = 'POSITIVE' | 'NEGATIVE' | 'NEUTRAL' | 'MIXED'

export interface Metric {
  key: string
  label: string
  value: number | null
  unit: string
  period: string | null
  reason: string | null
  direction: string | null
  inputs: Record<string, number>
}

export interface Freshness {
  retrieved_at: string
  data_timestamp: string | null
  reporting_period: string | null
  label: string | null
}

export interface CompanyProfile {
  symbol: string
  name: string | null
  exchange: string | null
  sector: string | null
  industry: string | null
  currency: string | null
  market_cap: number | null
  shares_outstanding: number | null
  website: string | null
  business_summary: string | null
  source: string
  retrieved_at: string | null
  missing: string[]
}

export type SeriesPoint = [string, number | null]

export interface MetricsBundle {
  symbol: string
  kind: PeriodKind
  period: string | null
  coverage_note: string | null
  source: string
  freshness: Freshness | null
  metrics: Record<string, Metric>
  growth: Record<string, Metric>
  ratio_series: Record<string, SeriesPoint[]>
  statement_series: Record<string, SeriesPoint[]>
  unavailable_reason: string | null
}

export interface TrendFinding {
  key: string
  label: string
  direction: string
  strength: string | null
  periods_used: number
  evidence: SeriesPoint[]
  explanation: string
  confidence: string
  unit: string
}

export interface Trends {
  symbol: string
  kind: PeriodKind
  findings: TrendFinding[]
  summary: Record<string, number>
  narrative: string
  coverage_note: string | null
}

export interface QualitySignal {
  key: string
  label: string
  score: number | null
  detail: string
  value: number | null
  unit: string
}

export interface QualityComponent {
  key: string
  label: string
  score: number | null
  weight: number
  detail: string
  signals: QualitySignal[]
}

export interface Quality {
  symbol: string
  score: number | null
  band: string
  components: QualityComponent[]
  positives: string[]
  negatives: string[]
  missing_data: string[]
  explanation: string
  coverage: number
  confidence: string
  weights: Record<string, number>
  disclaimer: string
  period_label: string | null
  statement_kind: string | null
  narrative: string
}

export interface RedFlag {
  key: string
  label: string
  severity: Severity
  explanation: string
  period: string | null
  metrics: Record<string, number | null>
  confidence: string
  data_limitations: string | null
}

export interface SkippedCheck {
  key: string
  label: string
  reason: string
}

export interface RedFlags {
  symbol: string
  flags: RedFlag[]
  checks_performed: string[]
  checks_skipped: SkippedCheck[]
  counts: Record<string, number>
  highest_severity: Severity | null
  summary: string
  statement_kind: string | null
  period_label: string | null
  narrative: string
}

export interface ValuationMultiple {
  key: string
  label: string
  value: number | null
  band: string | null
  basis: string | null
  reason: string | null
  inputs: Record<string, number>
}

export interface PeerComparison {
  key: string
  label: string
  subject: number | null
  peer_median: number | null
  peer_count: number
  position: string | null
  reason: string | null
  peers_used: string[]
}

export interface HistoricalValuation {
  key: string
  label: string
  samples: SeriesPoint[]
  current: number | null
  sample_median: number | null
  position: string | null
  reason: string | null
  limitation: string | null
}

export interface Valuation {
  symbol: string
  multiples: ValuationMultiple[]
  market_cap: number | null
  market_cap_band: string | null
  peers: PeerComparison[]
  historical: HistoricalValuation[]
  risks: string[]
  observations: string[]
  limitations: string[]
  summary: string
  source: string | null
  narrative: string
}

export interface NewsArticle {
  id: string
  title: string
  url: string | null
  provider_name: string | null
  summary: string | null
  published_at: string | null
  retrieved_at: string | null
  source_tier: string
  content_type: string | null
  tickers: string[]
  source: string
  age_hours: number | null
}

export interface NewsClassification {
  category: string
  label: string
  confidence: string
  score: number
  runner_up: string | null
  runner_up_score: number
  matched: string[]
  detail: string
}

export interface Materiality {
  amount: number | null
  currency: string
  revenue_share_pct: number | null
  market_cap_share_pct: number | null
  execution_years: number | null
  annualised_revenue_share_pct: number | null
  band: string | null
  reason: string | null
  detail: string
}

export interface MarketReaction {
  measured: boolean
  move_pct: number | null
  sessions: number | null
  already_reacted: boolean | null
  reason: string | null
  detail: string
}

export interface NewsAnalysis {
  article: NewsArticle
  classification: NewsClassification
  sentiment: Sentiment
  impact: Severity
  horizon: string
  catalyst_or_risk: string
  company_relevance: string
  confidence: string
  source_reliability: string
  explanation: string
  amounts: { text: string; value: number | null; currency: string; convertible: boolean; reason: string | null }[]
  materiality: Materiality
  market_reaction: MarketReaction
  direction_cues: Record<string, string[]>
}

export interface EventGroup {
  key: string
  representative: NewsAnalysis
  source_count: number
  corroborated: boolean
  best_tier: string
  attribution: Record<string, string>
  reasons: string[]
  summary: string
  members: NewsArticle[]
}

export interface NewsFeed {
  symbol: string
  events: EventGroup[]
  article_count: number
  unique_events: number
  duplicates_removed: number
  sentiment_counts: Record<string, number>
  impact_counts: Record<string, number>
  providers_tried: string[]
  providers_failed: Record<string, string>
  source: string
  retrieved_at: string | null
  unavailable_reason: string | null
  dedupe_note: string
  narrative: string
}

export interface CorporateEvent {
  kind: string
  event_date: string | null
  title: string
  status: string
  detail: string | null
  amount: number | null
  source: string
}

export interface AssessedEvent {
  event: CorporateEvent
  importance: Severity
  days_away: number | null
  timing: string
  potential_catalyst: string | null
  potential_risk: string | null
  note: string
}

export interface EventsFeed {
  symbol: string
  upcoming: AssessedEvent[]
  past: AssessedEvent[]
  unsupported: Record<string, string>
  errors: Record<string, string>
  source: string | null
  retrieved_at: string | null
  summary: string
  unavailable_reason: string | null
  event_risk_within_days: number | null
  news_derived: Record<string, string>[]
}

export interface TechnicalView {
  status: string | null
  trend: string | null
  momentum: string | null
  volume: string | null
  structure: string | null
  volatility: string | null
  support: number[]
  resistance: number[]
  score: number | null
  score_band: string | null
  setup_conclusion: string | null
  valid_setups: string[]
  entry_context: string[]
  invalidation: string[]
  cannot_calculate: string[]
  as_of: string | null
  unavailable_reason: string | null
}

export interface FundamentalView {
  quality_score: number | null
  quality_band: string | null
  revenue_growth: number | null
  profit_growth: number | null
  operating_margin: number | null
  net_margin: number | null
  roe: number | null
  roce: number | null
  debt_to_equity: number | null
  cash_conversion: number | null
  valuation_summary: string | null
  red_flag_counts: Record<string, number>
  high_severity_flags: string[]
  period_label: string | null
  statement_kind: string | null
  missing: string[]
  unavailable_reason: string | null
}

export interface NewsView {
  event_count: number
  article_count: number
  sentiment_counts: Record<string, number>
  impact_counts: Record<string, number>
  positive_catalysts: string[]
  negative_catalysts: string[]
  high_impact: string[]
  upcoming_events: string[]
  event_risk_within_days: number | null
  unavailable_reason: string | null
  note: string | null
}

export interface Alignment {
  key: string
  kind: 'agreement' | 'conflict' | 'caution'
  headline: string
  detail: string
  views: string[]
}

export interface CombinedIntelligence {
  symbol: string
  name: string | null
  technical: TechnicalView
  fundamental: FundamentalView
  news: NewsView
  alignments: Alignment[]
  data_gaps: string[]
  generated_at: string | null
  notice: string
  narrative: string
}

export interface ResearchReport {
  symbol: string
  generated_at: string | null
  company: {
    symbol: string
    name: string | null
    exchange: string | null
    sector: string | null
    industry: string | null
    market_cap: number | null
    market_cap_band: string | null
    currency: string | null
    business_summary: string | null
    retrieved_at: string | null
    missing: string[]
  }
  fundamental_summary: string
  technical_summary: string
  news_summary: string
  trend_summary: string
  quality: Quality | null
  red_flags: RedFlags | null
  valuation: Valuation | null
  events: EventsFeed | null
  combined: CombinedIntelligence | null
  news_events: Record<string, string>[]
  holdings: {
    symbol: string
    insiders_pct: number | null
    institutions_pct: number | null
    source: string
    retrieved_at: string | null
    notes: string[]
    unsupported: string[]
  } | null
  risks: {
    financial: string[]
    valuation: string[]
    technical: string[]
    news: string[]
    data: string[]
    total: number
  }
  data_quality: {
    sources: string[]
    freshness: Record<string, string>
    statement_periods: string | null
    coverage_notes: string[]
    unsupported: Record<string, string>
    provider_errors: Record<string, string>
    verdict: string
    detail: string
  }
  conclusion: {
    overall_assessment: string
    strengths: string[]
    weaknesses: string[]
    risks: string[]
    catalysts: string[]
    needs_investigation: string[]
    missing_information: string[]
    data_quality: string
    ai_summary: string | null
    ai_status: string
  }
  notice: string
}

export interface ComparisonCell {
  symbol: string
  value: number | null
  rank: number | null
  reason: string | null
}

export interface FundamentalComparison {
  symbols: string[]
  rows: {
    key: string
    label: string
    unit: string
    higher_is_better: boolean
    cells: ComparisonCell[]
    unranked: Record<string, string>
    best: string | null
  }[]
  names: Record<string, string>
  red_flags: Record<string, Record<string, number>>
  errors: Record<string, string>
  notes: string[]
  disclaimer: string
}

export interface ProviderHealth {
  key: string
  label: string
  kind: string
  enabled: boolean
  configured: boolean
  status: string
  note: string
  last_ok_at: string | null
  last_error: string | null
  calls: number
  failures: number
  rate_limited: number
}

export interface ProvidersInfo {
  providers: ProviderHealth[]
  unsupported_metrics: Record<string, string>
  unsupported_events: Record<string, string>
  ai: Record<string, unknown>
  note: string
}
