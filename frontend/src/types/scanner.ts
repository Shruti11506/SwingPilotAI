/** Types mirroring backend/app/schemas/scanner.py.
 *  `null` means "not available" and renders differently from 0.
 */

export type MarkValue = 'interested' | 'watch' | 'rejected'

export interface UniverseOption {
  key: string
  name: string
  source: string
  refreshable: boolean
  note: string | null
}

export interface UnsupportedUniverse {
  key: string
  name: string
  reason: string
}

export interface UniverseList {
  available: UniverseOption[]
  unsupported: UnsupportedUniverse[]
}

export interface StockInfo {
  symbol: string
  name: string | null
  industry: string | null
  isin: string | null
  exchange: string
}

export interface UniverseDetail {
  key: string
  name: string
  source: string
  as_of: string | null
  is_fallback: boolean
  size: number
  constituents: StockInfo[]
  note: string | null
}

export interface WatchlistInfo {
  id: number
  name: string
  description: string | null
  symbols: string[]
  created_at: string | null
}

export interface ProfileCriterion {
  key: string
  label: string
  required: boolean
}

export interface ProfileInfo {
  key: string
  name: string
  description: string
  caveat: string
  criteria: ProfileCriterion[]
  weights: Record<string, number>
}

export interface CriterionOutcomeInfo {
  key: string
  label: string
  passed: boolean | null
  detail: string
  required: boolean
}

export interface ComponentScoreInfo {
  key: string
  label: string
  value: number | null
  weight: number
  contribution: number | null
  detail: string
}

export interface ScoreInfo {
  total: number | null
  components: ComponentScoreInfo[]
  positives: string[]
  concerns: string[]
  data_quality: number
  coverage: number
  disclaimer: string
}

export interface MetricsInfo {
  symbol: string
  name: string
  price: number | null
  previous_close: number | null
  change_pct: number | null
  returns: Record<string, number | null>
  ema20: number | null
  ema50: number | null
  ema200: number | null
  trend: string | null
  trend_label: string | null
  trend_score: number | null
  structure: string | null
  ema_aligned: boolean | null
  above_ema20: boolean | null
  above_ema50: boolean | null
  above_ema200: boolean | null
  rsi14: number | null
  momentum_pct: number | null
  atr14: number | null
  atr_pct: number | null
  hist_vol_pct: number | null
  daily_range_pct: number | null
  volume: number | null
  avg_volume20: number | null
  relative_volume: number | null
  avg_traded_value20: number | null
  relative_strength: Record<string, number | null>
  high_52w: number | null
  low_52w: number | null
  pct_from_52w_high: number | null
  nearest_resistance: number | null
  nearest_support: number | null
  distance_to_resistance_pct: number | null
  distance_to_support_pct: number | null
  pullback_from_recent_high_pct: number | null
  as_of: string | null
  bars_available: number
  source: string | null
  missing: string[]
}

export interface CandidateInfo {
  rank: number | null
  symbol: string
  name: string
  score: ScoreInfo
  metrics: MetricsInfo
  criteria: CriterionOutcomeInfo[]
  mark: MarkValue | null
}

export interface RejectionInfo {
  symbol: string
  name: string
  stage: string
  code: string
  reason: string
  details: string[]
}

export interface ScanResponse {
  scan_id: number | null
  status: 'completed' | 'partial' | 'failed'
  profile_key: string
  profile_name: string
  universe_key: string
  universe_name: string
  started_at: string
  finished_at: string
  duration_ms: number
  evaluated: number
  passed: number
  rejected: number
  candidates: CandidateInfo[]
  rejections: RejectionInfo[]
  data_as_of: string | null
  source: string | null
  source_note: string | null
  delayed: boolean
  coverage_pct: number | null
  failed_symbols: string[]
  provider_errors: string[]
  warnings: string[]
  config: Record<string, unknown>
  score_disclaimer: string
}

export interface ScanRequest {
  universe?: string
  profile?: string
  watchlist_id?: number | null
  limit?: number
  persist?: boolean
  eligibility?: Record<string, number | boolean | null>
  custom?: Record<string, unknown>
}

export interface ScanHistoryEntry {
  id: number
  started_at: string
  duration_ms: number
  status: string
  profile_key: string
  universe_key: string
  evaluated: number
  passed: number
  rejected: number
  data_as_of: string | null
}
