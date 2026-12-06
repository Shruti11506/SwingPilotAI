/** Types mirroring backend/app/schemas/market.py.
 *
 *  `null` means "not available" and is rendered differently from 0.
 */

export type DataState = 'ok' | 'stale' | 'unavailable'

export interface SourceInfo {
  name: string
  note: string
  delayed: boolean
  fetched_at: string | null
  as_of: string | null
  as_of_note: string | null
  state: DataState
  coverage_pct: number | null
  failed_symbols: string[]
}

export interface CandlePoint {
  d: string
  o: number
  h: number
  l: number
  c: number
  v: number | null
}

export interface EmaValues {
  ema20: number | null
  ema50: number | null
  ema200: number | null
}

export interface TrendInfo {
  classification: string
  label: string
  score: number
  structure: string | null
  momentum_pct: number | null
  emas: EmaValues
  evidence: string[]
  insufficient_data: boolean
}

export interface IndexSummary {
  key: string
  name: string
  symbol: string
  available: boolean
  unavailable_reason: string | null
  last_close: number | null
  previous_close: number | null
  change: number | null
  change_pct: number | null
  day_high: number | null
  day_low: number | null
  as_of: string | null
  trend: TrendInfo | null
  weekly_trend: TrendInfo | null
  history: CandlePoint[]
  weekly_history: CandlePoint[]
}

export interface BreadthInfo {
  advancing: number | null
  declining: number | null
  unchanged: number | null
  advance_decline_ratio: number | null
  pct_above_ema: Record<string, number | null>
  new_52w_highs: number | null
  new_52w_lows: number | null
  participation: string
  participation_label: string
  score: number | null
  universe_name: string | null
  universe_size: number
  symbols_with_data: number
  universe_is_fallback: boolean
  universe_as_of: string | null
  unavailable: string[]
  evidence: string[]
}

export interface SectorInfo {
  key: string
  name: string
  symbol: string
  available: boolean
  unavailable_reason: string | null
  returns: Record<string, number | null>
  relative_strength: Record<string, number | null>
  trend: string | null
  trend_label: string | null
  momentum_pct: number | null
  above_ema50: boolean | null
  rank: number | null
  rotation: string | null
  score: number | null
  as_of: string | null
}

export interface SectorsInfo {
  sectors: SectorInfo[]
  leading: string[]
  improving: string[]
  weakening: string[]
  lagging: string[]
  benchmark_name: string | null
  participation_score: number | null
  evidence: string[]
}

export interface VolatilityInfo {
  classification: string
  label: string
  atr_value: number | null
  atr_pct: number | null
  historical_vol_pct: number | null
  percentile: number | null
  daily_range_pct: number | null
  gap_pct: number | null
  vix: number | null
  vix_change_pct: number | null
  implication: string
  evidence: string[]
  unavailable: string[]
}

export interface ZoneInfo {
  lower: number
  upper: number
  mid: number
  touches: number
  kind: string
  distance_pct: number | null
}

export interface LevelsInfo {
  price: number | null
  support: ZoneInfo[]
  resistance: ZoneInfo[]
  breakout_level: number | null
  breakdown_level: number | null
  evidence: string[]
  unavailable: string[]
}

export interface RegimeComponentInfo {
  key: string
  label: string
  score: number | null
  weight: number
  detail: string
  available: boolean
}

export interface RegimeInfo {
  classification: string
  label: string
  score: number | null
  confidence: number
  components: RegimeComponentInfo[]
  posture: string
  posture_label: string
  posture_detail: string
  volatility_override: boolean
  evidence: string[]
  limitations: string[]
  weights: Record<string, number>
}

export interface BriefingSectionInfo {
  title: string
  lines: string[]
}

export interface BriefingInfo {
  as_of: string | null
  headline: string
  sections: BriefingSectionInfo[]
  disclaimer: string
}

export interface MarketOverview {
  source: SourceInfo
  regime: RegimeInfo
  indices: IndexSummary[]
  breadth: BreadthInfo
  sectors: SectorsInfo
  volatility: VolatilityInfo
  levels: LevelsInfo
  briefing: BriefingInfo
}
