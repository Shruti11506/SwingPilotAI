export interface TradeTag {
  id: number
  name: string
  colour: string
}

export interface JournalInsight {
  id: number
  category: string
  severity: 'info' | 'warning' | 'critical'
  title: string
  body: string
  created_at: string
}

export interface JournalEntry {
  id: number
  position_id: number | null
  symbol: string
  direction: 'long' | 'short'
  entry_date: string
  exit_date: string | null
  entry_price: number
  exit_price: number | null
  shares: number
  stop_loss: number | null
  take_profit: number | null
  pnl: number | null
  pnl_pct: number | null
  r_multiple: number | null
  outcome: 'win' | 'loss' | 'breakeven' | 'open' | null
  setup_type: string | null
  timeframe: string | null
  market_condition: string | null
  emotion_score: number | null
  followed_plan: boolean | null
  pre_trade_notes: string
  post_trade_notes: string
  lessons_learned: string
  ai_summary: string | null
  ai_score: number | null
  extra: Record<string, unknown>
  created_at: string
  updated_at: string
  tags: TradeTag[]
  insights: JournalInsight[]
}

export interface DimensionBreakdown {
  dimension: string
  value: string
  count: number
  win_rate: number
  total_pnl: number
  avg_pnl: number
  profit_factor: number
}

export interface StreakOut {
  current: number
  current_type: string | null
  best_win: number
  worst_loss: number
}

export interface JournalStats {
  total_entries: number
  closed_entries: number
  win_rate: number
  avg_r_multiple: number
  profit_factor: number
  expectancy: number
  sharpe_ratio: number
  max_drawdown_pct: number
  avg_process_score: number
  plan_follow_rate: number
  avg_emotion_score: number
  streak: StreakOut
  by_setup: DimensionBreakdown[]
  by_market_condition: DimensionBreakdown[]
  by_timeframe: DimensionBreakdown[]
}

export interface LessonOut {
  lesson: string
  source_entry_ids: (number | null)[]
  frequency: number
}

export interface TopSetupOut {
  setup_type: string
  count: number
  avg_r: number
  win_rate: number
}

export interface KnowledgeBase {
  top_lessons: LessonOut[]
  top_setups: TopSetupOut[]
  improvement_suggestions: string[]
}

export interface MistakePattern {
  id: number
  name: string
  description: string
  category: string
  occurrences: number
  total_pnl_impact: number
  entry_ids: number[]
  suggestion: string
  last_seen: string | null
  created_at: string
  updated_at: string
}

export interface AIContext {
  summary: string
  win_rate: number
  avg_r: number
  top_setup: string | null
  plan_follow_rate: number
  recent_lessons: string[]
  patterns_detected: number
}
