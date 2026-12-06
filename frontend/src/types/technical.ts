/** Mirrors backend/app/schemas/technical.py. null = unavailable, never 0. */

export interface DataQualityInfo {
  status: string
  bars_in: number
  bars_out: number
  dropped_invalid: number
  dropped_duplicate: number
  gaps_detected: number
  first_day: string | null
  last_day: string | null
  age_days: number | null
  stale: boolean
  issues: string[]
  cannot_calculate: string[]
}

export interface Candle { d: string; o: number; h: number; l: number; c: number; v: number | null }

export interface IndicatorsOut {
  sma20: number | null; sma50: number | null; sma200: number | null
  ema20: number | null; ema50: number | null; ema200: number | null
  rsi14: number | null
  macd_line: number | null; macd_signal: number | null; macd_histogram: number | null
  atr14: number | null; atr_pct: number | null; roc10: number | null
  bollinger_upper: number | null; bollinger_middle: number | null
  bollinger_lower: number | null; bollinger_bandwidth_pct: number | null
  adx14: number | null; plus_di: number | null; minus_di: number | null
  unavailable: string[]
}

export interface ComponentOut {
  key: string; label: string; score: number | null; weight: number; detail: string
}

export interface TrendOut {
  classification: string; label: string; score: number | null; confidence: number
  short_term: string | null; medium_term: string | null; long_term: string | null
  emas: Record<string, number | null>; smas: Record<string, number | null>
  slopes: Record<string, number | null>; distances: Record<string, number | null>
  alignment: string | null; adx: number | null; trend_strength: string | null
  consistency_pct: number | null; deterioration: string[]
  components: ComponentOut[]; evidence: string[]; conflicts: string[]; unavailable: string[]
}

export interface MomentumOut {
  classification: string; label: string; score: number | null
  rsi14: number | null; rsi_zone: string | null; rsi_interpretation: string
  macd_line: number | null; macd_signal: number | null; macd_histogram: number | null
  macd_cross: string | null; histogram_trend: string | null
  roc10: number | null; roc20: number | null; acceleration: string | null
  consistency_pct: number | null; divergence: string | null
  evidence: string[]; conflicts: string[]; unavailable: string[]
}

export interface VolumeOut {
  classification: string; label: string
  current: number | null; average20: number | null; average50: number | null
  relative: number | null; trend: string | null; price_change_pct: number | null
  confirms_price: boolean | null; breakout_confirmed: boolean | null
  divergence: string | null; interpretation: string
  evidence: string[]; conflicts: string[]; unavailable: string[]
}

export interface StructureOut {
  classification: string; label: string; confirmed: boolean
  swing_highs: { day: string; price: number; kind: string }[]
  swing_lows: { day: string; price: number; kind: string }[]
  higher_highs: boolean | null; higher_lows: boolean | null
  lower_highs: boolean | null; lower_lows: boolean | null
  compression: boolean | null; range_high: number | null; range_low: number | null
  recent_breakout: boolean; recent_breakdown: boolean
  pullback_pct: number | null; structure_shift: string | null
  evidence: string[]; conflicts: string[]; unavailable: string[]
}

export interface ZoneOut {
  kind: string; lower: number; upper: number; mid: number
  touches: number; strength: number; last_touch: string | null
  recency_candles: number | null; distance_pct: number | null
  reaction_pct: number | null; evidence: string
}

export interface LevelsOut {
  price: number | null; support: ZoneOut[]; resistance: ZoneOut[]
  recent_high: number | null; recent_low: number | null
  breakout_level: number | null; breakdown_level: number | null
  tolerance_pct: number | null; method: string
  evidence: string[]; unavailable: string[]
}

export interface VolatilityOut {
  classification: string; label: string
  atr14: number | null; atr_pct: number | null; percentile: number | null
  historical_vol_pct: number | null; average_daily_range_pct: number | null
  range_state: string | null; gap_pct: number | null; recent_gaps: number
  implication: string; thresholds: Record<string, number>
  evidence: string[]; unavailable: string[]
}

export interface SetupOut {
  key: string; name: string; status: string; status_label: string
  valid: boolean; confidence: string
  evidence: string[]; concerns: string[]
  conditions_to_confirm: string[]; invalidation: string | null
}

export interface SetupScanOut {
  setups: SetupOut[]; conclusion: string; reasons_no_setup: string[]
}

export interface TradeLevelsOut {
  available: boolean; setup_key: string | null
  entry_zone_low: number | null; entry_zone_high: number | null; entry_trigger: string | null
  stop_loss: number | null; stop_basis: string | null; invalidation: string | null
  target1: number | null; target1_basis: string | null
  target2: number | null; target2_basis: string | null
  risk_per_share: number | null; reward_per_share: number | null; risk_reward: number | null
  distance_to_entry_pct: number | null; stop_distance_pct: number | null
  deterioration: string[]; refused_because: string[]; disclaimer: string
}

export interface ScoreComponentOut {
  key: string; label: string; value: number | null; weight: number
  points: number | null; detail: string
}

export interface ScoreOut {
  total: number | null; components: ScoreComponentOut[]
  positives: string[]; negatives: string[]
  coverage: number; data_quality_factor: number
  interpretation: string; disclaimer: string; weights: Record<string, number>
}

export interface TechnicalReport {
  symbol: string; name: string; exchange: string; timeframe: string; status: string
  price: number | null; previous_close: number | null
  change: number | null; change_pct: number | null
  returns: Record<string, number | null>
  source: string | null; delayed: boolean
  as_of: string | null; fetched_at: string | null; age_days: number | null
  candles_analysed: number
  data_quality: DataQualityInfo | null
  indicators: IndicatorsOut | null
  trend: TrendOut | null
  momentum: MomentumOut | null
  volume: VolumeOut | null
  structure: StructureOut | null
  levels: LevelsOut | null
  volatility: VolatilityOut | null
  setups: SetupScanOut | null
  trade_levels: Record<string, TradeLevelsOut>
  score: ScoreOut | null
  relative_strength_1m: number | null
  strengths: string[]; weaknesses: string[]; cannot_calculate: string[]
  candles: Candle[]
}

export interface ChartData {
  symbol: string; timeframe: string; as_of: string | null
  source: string | null; delayed: boolean
  candles: Candle[]
  ema20: (number | null)[]; ema50: (number | null)[]; ema200: (number | null)[]
  rsi14: (number | null)[]
  macd: { line: (number | null)[]; signal: (number | null)[]; histogram: (number | null)[] } | null
  zones: { kind: string; lower: number; upper: number; strength: number }[]
}

export interface ComparisonRow {
  symbol: string; name: string; status: string
  price: number | null; change_pct: number | null
  trend: string | null; trend_score: number | null
  momentum: string | null; structure: string | null
  volume: string | null; volatility: string | null
  relative_strength_1m: number | null; setup: string | null
  score: number | null; candles: number; data_quality: string | null
}

export interface ComparisonOut {
  rows: ComparisonRow[]; ranked_by_score: string[]
  summary: string[]; notes: string[]; disclaimer: string
}
