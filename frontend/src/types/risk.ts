/**
 * Types mirroring the Phase 7 backend schemas (app/schemas/risk.py).
 *
 * `null` means the backend could not produce the figure and always arrives with
 * a reason nearby. The UI renders the reason; it never substitutes a zero.
 */

export type Verdict =
  | 'APPROVED'
  | 'APPROVED_REDUCED_SIZE'
  | 'WARNING'
  | 'REJECTED'
  | 'BLOCKED_BY_RISK_LIMIT'

export type Preset = 'conservative' | 'moderate' | 'aggressive' | 'custom'
export type RiskAction = 'normal' | 'caution' | 'reduced_risk' | 'trading_blocked'

export interface RiskProfile {
  name: string
  preset: Preset
  total_capital: number
  deployed_capital: number
  available_cash: number
  max_risk_per_trade_pct: number
  min_risk_reward: number
  max_portfolio_risk_pct: number
  max_capital_deployment_pct: number
  max_open_positions: number
  max_positions_per_sector: number
  max_stock_exposure_pct: number
  max_sector_exposure_pct: number
  max_correlated_group_exposure_pct: number
  restrict_correlated_exposure: boolean
  max_daily_loss_pct: number
  max_weekly_loss_pct: number
  max_drawdown_pct: number
  include_unrealized_in_loss_limits: boolean
  drawdown_caution_pct: number
  drawdown_reduced_risk_pct: number
  drawdown_block_pct: number
  reduced_risk_factor: number
  reduce_risk_after_consecutive_losses: number | null
  consecutive_loss_risk_factor: number
  slippage_pct: number
  min_avg_traded_value: number
  max_position_vs_adv_pct: number
  event_risk_days: number
  event_risk_size_factor: number
  horizon: string
  prohibit_averaging_down: boolean
  max_risk_per_trade_amount: number
  max_portfolio_risk_amount: number
  max_deployable_amount: number
  persisted: boolean
  note: string
}

export type RiskProfileUpdate = Partial<
  Omit<
    RiskProfile,
    | 'available_cash'
    | 'max_risk_per_trade_amount'
    | 'max_portfolio_risk_amount'
    | 'max_deployable_amount'
    | 'persisted'
    | 'note'
    | 'consecutive_loss_risk_factor'
  >
>

export interface PositionRisk {
  symbol: string
  quantity: number
  entry_price: number
  current_price: number | null
  stop_loss: number | null
  sector: string | null
  capital_deployed: number
  market_value: number
  unrealized_pnl: number | null
  original_risk: number | null
  current_risk_at_stop: number | null
  risk_pct_of_capital: number | null
  exposure_pct: number | null
  stop_breached: boolean | null
  gap_risk: number | null
  status: string
  note: string
}

export interface ExposureBucket {
  key: string
  capital: number
  risk: number
  exposure_pct: number
  position_count: number
  over_limit: boolean
  limit_pct: number | null
}

export interface PortfolioRisk {
  total_capital: number
  total_market_value: number
  total_deployed: number
  available_cash: number
  deployment_pct: number
  total_exposure_pct: number
  total_planned_risk: number
  portfolio_risk_pct: number
  remaining_risk_capacity: number
  total_unrealized: number | null
  total_gap_risk: number
  position_count: number
  positions: PositionRisk[]
  stock_exposure: ExposureBucket[]
  sector_exposure: ExposureBucket[]
  warnings: string[]
  breaches: string[]
  notes: string[]
}

export interface ConstraintCeiling {
  key: string
  label: string
  max_quantity: number | null
  detail: string
  applied: boolean
}

export interface NetRisk {
  quantity: number
  capital_required: number
  gross_risk: number
  estimated_entry_charges: number
  estimated_exit_charges_at_stop: number
  estimated_slippage: number
  net_risk_at_stop: number
  target1_gross_reward: number | null
  target1_net_reward: number | null
  target2_gross_reward: number | null
  target2_net_reward: number | null
  break_even_price: number | null
  note: string
  estimated: boolean
}

export interface PositionSizing {
  symbol: string
  requested_quantity: number | null
  risk_quantity: number | null
  capital_quantity: number | null
  portfolio_quantity: number | null
  exposure_quantity: number | null
  liquidity_quantity: number | null
  event_quantity: number | null
  final_quantity: number
  limiting_constraint: string | null
  ceilings: ConstraintCeiling[]
  capital_required: number
  remaining_capital: number
  planned_risk: number
  estimated_charges: number
  estimated_slippage: number
  effective_risk: number
  risk_pct_of_capital: number | null
  net: NetRisk | null
  approved: boolean
  explanation: string
  rejection_reason: string | null
}

export interface RiskCheck {
  key: string
  label: string
  passed: boolean
  detail: string
  severity: string
}

export interface StressOutcome {
  scenario: string
  adverse_move_pct: number
  exit_price: number
  gross_loss: number
  estimated_net_loss: number
  loss_pct_of_capital: number | null
  note: string
}

export interface TradeStress {
  symbol: string
  quantity: number
  entry_price: number
  stop_loss: number
  planned_risk: number
  outcomes: StressOutcome[]
  disclaimer: string
}

export interface RiskAssessment {
  symbol: string
  name: string | null
  verdict: Verdict
  verdict_meaning: string
  approved_quantity: number
  requested_quantity: number | null
  limiting_constraint: string | null
  capital_required: number
  planned_risk: number
  risk_pct_of_capital: number | null
  effective_risk: number
  risk_reward: number | null
  meets_min_risk_reward: boolean | null
  checks: RiskCheck[]
  blocking_reasons: string[]
  warnings: string[]
  applied_constraints: string[]
  sizing: PositionSizing | null
  net: NetRisk | null
  stress: TradeStress | null
  portfolio_risk_pct_before: number | null
  portfolio_risk_pct_after: number | null
  remaining_risk_capacity: number | null
  drawdown_action: string | null
  phase6_decision: string | null
  explanation: string
  notice: string
  verdicts: Record<string, string>
}

export interface LossLimit {
  period: string
  window_start: string
  window_end: string
  realized_pnl: number
  unrealized_pnl: number | null
  loss_so_far: number
  limit_amount: number
  utilization_pct: number
  remaining_capacity: number
  state: string
  includes_unrealized: boolean
  blocks_new_positions: boolean
  reason: string
}

export interface Drawdown {
  initial_capital: number | null
  current_equity: number | null
  peak_equity: number | null
  drawdown_amount: number
  drawdown_pct: number
  max_drawdown_pct: number
  recovered: boolean
  action: RiskAction
  risk_factor: number
  blocks_new_positions: boolean
  reason: string
  data_available: boolean
  note: string
}

export interface PortfolioStressScenario {
  name: string
  description: string
  total_loss: number
  loss_pct_of_capital: number
  resulting_equity: number
  affected_positions: number
  note: string
}

export interface PortfolioStress {
  total_capital: number
  scenarios: PortfolioStressScenario[]
  disclaimer: string
  limitations: string[]
}

export interface ProposalInput {
  symbol: string
  entry_price: number
  stop_loss: number
  target1?: number | null
  target2?: number | null
  direction?: 'long' | 'short'
  sector?: string | null
  requested_quantity?: number | null
  avg_traded_value_20d?: number | null
  days_to_event?: number | null
  risk_reward?: number | null
  opportunity_score?: number | null
  decision?: string | null
  name?: string | null
}

export interface RiskCapabilities {
  verdicts: Record<string, string>
  presets: string[]
  risk_actions: string[]
  sizing_constraints: string[]
  default_stress_levels: Record<string, number>
  charge_rates: Record<string, number>
  charges_note: string
  tools: string[]
  not_implemented: string[]
  persistence_available: boolean
  note: string
}
