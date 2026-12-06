/**
 * Types mirroring the Phase 6 backend schemas (app/schemas/decision.py).
 *
 * `null` means the backend could not produce the figure and always arrives with
 * a reason nearby. The UI renders the reason; it never substitutes a zero.
 */

export type Decision =
  | 'STRONG_CANDIDATE'
  | 'CANDIDATE'
  | 'WATCHLIST'
  | 'WAIT_FOR_CONFIRMATION'
  | 'NO_TRADE'
  | 'REJECTED'

export type CriticVerdict = 'PASS' | 'CAUTION' | 'FAIL'

export type SetupStatus =
  | 'FORMING'
  | 'DEVELOPING'
  | 'APPROACHING_TRIGGER'
  | 'TRIGGERED'
  | 'CONFIRMED'
  | 'FAILED'
  | 'INVALIDATED'
  | 'EXPIRED'

export type RiskPreference = 'low' | 'moderate' | 'high'
export type Horizon = '1w' | '2w' | '1m' | '3m'

export interface Preferences {
  capital?: number | null
  horizon?: Horizon
  risk_preference?: RiskPreference
  max_positions?: number | null
  preferred_sectors?: string[]
  excluded_symbols?: string[]
  existing_positions?: string[]
  max_acceptable_loss?: number | null
}

export interface Signal {
  key: string
  label: string
  direction: number
  strength: number
  confidence: number
  detail: string
  evidence: string[]
  available: boolean
  stale: boolean
  unavailable_reason: string | null
  word: string
}

export interface Conflict {
  key: string
  headline: string
  detail: string
  severity: string
  signals: string[]
}

export interface Veto {
  key: string
  headline: string
  detail: string
  effect: string
}

export interface Fusion {
  symbol: string
  score: number | null
  label: string
  signals: Signal[]
  agreements: string[]
  conflicts: Conflict[]
  vetoes: Veto[]
  weak_evidence: string[]
  missing: string[]
  stale: string[]
  coverage: number
  weights_used: Record<string, number>
  methodology: string
  explanation: string
}

export interface ClassifiedSetup {
  key: string
  name: string
  description: string
  status: SetupStatus
  status_meaning: string
  direction: string
  quality: string
  actionable: boolean
  evidence: string[]
  confirmation_conditions: string[]
  entry_trigger: string | null
  invalidation: string[]
  risks: string[]
}

export interface SetupClassification {
  symbol: string
  setups: ClassifiedSetup[]
  primary: ClassifiedSetup | null
  conclusion: string
  reasons_none: string[]
  unavailable_reason: string | null
  statuses_supported: string[]
}

export interface RiskReward {
  direction: string
  entry_used: number | null
  entry_basis: string
  entry_low: number | null
  entry_high: number | null
  stop_loss: number | null
  target1: number | null
  target2: number | null
  risk_per_share: number | null
  reward_per_share: number | null
  risk_reward: number | null
  risk_reward_t2: number | null
  risk_reward_worst_fill: number | null
  risk_pct: number | null
  reward_pct: number | null
  reward_pct_t2: number | null
  threshold: number
  meets_threshold: boolean | null
  valid: boolean
  errors: string[]
  notes: string[]
  summary: string
}

export interface TradeLevels {
  symbol: string
  setup_key: string | null
  setup_name: string | null
  direction: string
  available: boolean
  source: string
  entry_zone_low: number | null
  entry_zone_high: number | null
  entry_trigger: string | null
  entry_rationale: string
  immediate_entry_justified: boolean | null
  waiting_preferred: boolean | null
  waiting_rationale: string
  confirmation_conditions: string[]
  stop_loss: number | null
  stop_basis: string
  stop_rationale: string
  target1: number | null
  target1_basis: string
  target2: number | null
  target2_basis: string
  target_rationale: string
  invalidation: string[]
  risk_reward: RiskReward | null
  refused_because: string[]
  warnings: string[]
  disclaimer: string
}

export interface OpportunityComponent {
  key: string
  label: string
  score: number | null
  weight: number
  detail: string
}

export interface Opportunity {
  symbol: string
  name: string | null
  score: number | null
  band: string
  components: OpportunityComponent[]
  supporting_evidence: string[]
  contradictory_evidence: string[]
  risks: string[]
  missing_information: string[]
  setup_quality: string
  setup_status: string | null
  data_quality: string
  coverage: number
  confidence: string
  explanation: string
  disclaimer: string
  evaluated_at: string | null
  weights: Record<string, number>
}

export interface SafetyFinding {
  key: string
  label: string
  severity: string
  detail: string
}

export interface Safety {
  symbol: string
  actionable: boolean
  verdict: string
  confidence_factor: number
  price_age_days: number | null
  findings: SafetyFinding[]
  checks_performed: string[]
  checks_skipped: string[]
}

export interface Concern {
  key: string
  headline: string
  severity: string
  evidence: string
  failure_scenario: string
}

export interface Critic {
  symbol: string
  verdict: CriticVerdict
  counter_thesis: string
  concerns: Concern[]
  failure_scenarios: string[]
  unresolved: string[]
  invalidation_conditions: string[]
  checks_performed: string[]
  checks_skipped: string[]
  better_alternative_note: string
}

export interface DecisionResult {
  symbol: string
  decision: Decision
  definition: string
  rationale: string
  primary_reasons: string[]
  blocking_reasons: string[]
  conditions_to_satisfy: string[]
  confidence: string
  actionable_now: boolean
  opportunity_score: number | null
  critic_verdict: string | null
  decided_at: string | null
  notice: string
  classifications: Record<string, string>
}

export interface Charges {
  buy_value: number
  sell_value: number
  brokerage: number
  stt: number
  exchange: number
  sebi: number
  stamp_duty: number
  gst: number
  dp_charges: number
  slippage: number
  total: number
  rates_used: Record<string, number>
  note: string
  estimated: boolean
}

export interface Outcome {
  label: string
  price: number | null
  assumption: string
  gross_pnl: number | null
  gross_pct_on_capital_used: number | null
  gross_pct_on_total_capital: number | null
  estimated_charges: number | null
  estimated_net_pnl: number | null
  estimated_net_pct_on_capital_used: number | null
  proceeds: number | null
}

export interface Budget {
  symbol: string
  feasible: boolean
  capital: number | null
  entry_price: number | null
  entry_basis: string
  shares: number
  capital_used: number | null
  capital_unused: number | null
  utilisation_pct: number | null
  risk_per_share: number | null
  total_risk: number | null
  total_risk_pct_of_capital: number | null
  within_max_loss: boolean | null
  outcomes: Outcome[]
  charges: Charges | null
  notes: string[]
  reasons_infeasible: string[]
  summary: string
  disclaimer: string
}

export interface TradePlan {
  symbol: string
  name: string | null
  exchange: string
  sector: string | null
  generated_at: string | null
  as_of: string | null

  decision: Decision
  decision_definition: string
  decision_rationale: string
  setup_name: string | null
  setup_status: string | null
  setup_quality: string | null
  opportunity_score: number | null
  technical_score: number | null
  fused_signal: number | null
  fundamental_assessment: string
  news_assessment: string
  market_regime: string
  actionable_now: boolean

  entry_zone_low: number | null
  entry_zone_high: number | null
  entry_trigger: string | null
  entry_rationale: string
  confirmation_conditions: string[]

  stop_loss: number | null
  stop_rationale: string
  target1: number | null
  target2: number | null
  target_rationale: string
  invalidation: string[]

  risk_per_share: number | null
  reward_per_share: number | null
  risk_reward: number | null
  risk_reward_worst_fill: number | null
  risk_pct: number | null
  reward_pct: number | null
  reward_pct_t2: number | null
  meets_risk_reward_threshold: boolean | null
  risk_reward_summary: string

  bullish_evidence: string[]
  bearish_evidence: string[]
  fundamental_strengths: string[]
  fundamental_weaknesses: string[]
  catalysts: string[]
  news: string[]
  event_risks: string[]
  signal_conflicts: string[]

  counter_thesis: string
  critic_verdict: CriticVerdict
  failure_scenarios: string[]
  major_concerns: string[]

  budget: Budget | null

  why_worth_considering: string[]
  why_it_might_fail: string[]
  what_must_happen_next: string[]
  waiting_or_entering: string
  data_limitations: string[]
  missing_information: string[]
  reasoning: Record<string, unknown>
  ai_status: string
  ai_summary: string | null
  notice: string
}

export interface RankedCandidate {
  symbol: string
  name: string | null
  rank: number | null
  decision: Decision
  opportunity_score: number | null
  fused_signal: number | null
  setup: string | null
  setup_status: string | null
  setup_quality: string | null
  risk_reward: number | null
  critic_verdict: string | null
  market_regime: string | null
  sector_rotation: string | null
  affordable: boolean | null
  shares_affordable: number | null
  capital_required: number | null
  conflicts: string[]
  blocking_reasons: string[]
  why: string
  error: string | null
}

export interface ComparisonRow {
  key: string
  label: string
  higher_is_better: boolean
  values: Record<string, unknown>
}

export interface Comparison {
  symbols: string[]
  candidates: RankedCandidate[]
  recommendation: string | null
  recommendation_reason: string
  runner_up: string | null
  no_trade: boolean
  rows: ComparisonRow[]
  errors: Record<string, string>
  notes: string[]
  disclaimer: string
}

export interface DecisionCapabilities {
  decisions: Record<string, string>
  setup_statuses: Record<string, string>
  signal_weights: Record<string, number>
  opportunity_weights: Record<string, number>
  fusion_methodology: string
  risk_reward_thresholds: Record<string, number>
  charge_rates: Record<string, number>
  charges_note: string
  tools: string[]
  not_implemented: string[]
}
