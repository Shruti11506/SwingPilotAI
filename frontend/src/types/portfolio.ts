// Phase 8 — Portfolio & Trade Management types (mirror of app/schemas/portfolio.py).
// A value that is unknown (e.g. no live price) is null, never 0.

export interface CapitalSummary {
  net_contributed: number
  deposits: number
  withdrawals: number
  available_cash: number
  invested_capital: number
  reserved_capital: number
  realized_pnl: number
  unrealized_pnl: number | null
  open_market_value: number | null
  total_equity: number | null
  total_charges: number
  capital_utilization_pct: number | null
  prices_missing: string[]
  note: string
}

export interface Position {
  position_id: number | null
  symbol: string
  name: string | null
  exchange: string
  sector: string | null
  direction: string
  status: string
  source: string
  total_bought: number
  remaining_quantity: number
  quantity_exited: number
  average_entry_price: number | null
  invested_amount: number
  current_price: number | null
  market_value: number | null
  unrealized_pnl: number | null
  realized_pnl: number
  return_pct: number | null
  stop_loss: number | null
  original_stop: number | null
  target1: number | null
  target2: number | null
  risk_per_share: number | null
  total_remaining_risk: number | null
  stop_breached: boolean | null
  holding_days: number | null
  price_stale: boolean
  price_as_of: string | null
  price_source: string | null
  setup_type: string
  opened_at: string | null
}

export interface Performance {
  closed_trades: number
  has_history: boolean
  low_confidence: boolean
  realized_pnl: number
  gross_profit: number
  gross_loss: number
  winning_trades: number
  losing_trades: number
  break_even_trades: number
  win_rate_pct: number | null
  loss_rate_pct: number | null
  profit_factor: number | null
  average_win: number | null
  average_loss: number | null
  average_return_per_trade: number | null
  best_trade: number | null
  worst_trade: number | null
  longest_winning_streak: number
  longest_losing_streak: number
  average_holding_days: number | null
  monthly: { month: string; realized_pnl: number }[]
  formula_notes: Record<string, string>
  note: string
}

export interface Overview {
  persistence_available: boolean
  note: string
  account: CapitalSummary
  open_count: number
  closed_count: number
  open_positions: Position[]
  performance: Performance
}

export interface LedgerEntry {
  kind: string
  amount: number
  cash_delta: number
  at: string
  symbol: string | null
  position_id: number | null
  reason: string
  note: string
  idempotency_key: string
}

export interface LedgerPage {
  entries: LedgerEntry[]
  total: number
  limit: number
  offset: number
}

export interface Transition {
  previous: string
  new: string
  at: string
  reason: string
  related_transaction: string | null
  price: number | null
}

export interface LevelChange {
  label: string | null
  previous_level: number | null
  new_level: number | null
  at: string
  reason: string
  source: string
}

export interface Journal {
  thesis: string
  entry_reason: string
  exit_rationale: string
  strategy: string
  setup_type: string
  market_conditions: string
  mistakes: string
  lessons: string
  emotional_notes: string
  tags: string[]
}

export interface PositionDetail {
  position: Position
  valuation: Record<string, unknown>
  events: Transition[]
  stop_history: LevelChange[]
  target_history: LevelChange[]
  journal: Journal
}

export interface RiskVerdict {
  verdict: string
  approved_quantity: number
  limiting_constraint: string | null
  blocking_reasons: string[]
  meaning: string
  notice: string
}

export interface OpenResult {
  position_id: number
  recorded_as: string
  position: Position
  risk: RiskVerdict | null
  risk_is_advisory: boolean
  deviations: string[]
  planned_entry: number | null
  risk_overridden: boolean
}

export interface Reconciliation {
  ok: boolean
  ledger_cash: number
  implied_cash: number
  cash_difference: number
  discrepancies: { code: string; detail: string; expected: number | null; actual: number | null }[]
  checks_run: string[]
}

export interface EquityPoint {
  at: string
  equity: number
  cash: number
  invested: number
  realized_pnl: number
  unrealized_pnl: number | null
}

export interface PortfolioCapabilities {
  lifecycle_states: string[]
  ledger_kinds: string[]
  exit_reasons: string[]
  persistence_available: boolean
  not_implemented: string[]
  note: string
}

export interface OpenManualInput {
  symbol: string
  quantity: number
  entry_price: number
  stop_loss?: number
  target1?: number
  target2?: number
  sector?: string
  name?: string
  exchange?: string
  direction?: string
  thesis?: string
  entry_rationale?: string
  setup_type?: string
  notes?: string
}

export interface ExitInput {
  quantity: number
  exit_price: number
  reason?: string
  note?: string
}

export interface JournalInput {
  thesis?: string
  entry_reason?: string
  exit_rationale?: string
  strategy?: string
  setup_type?: string
  market_conditions?: string
  mistakes?: string
  lessons?: string
  emotional_notes?: string
  tags?: string[]
}
