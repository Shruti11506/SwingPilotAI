import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { BudgetPanel } from '@/components/decision/BudgetPanel'
import { CriticPanel } from '@/components/decision/CriticPanel'
import { DecisionBanner } from '@/components/decision/DecisionBanner'
import { SignalGrid } from '@/components/decision/SignalGrid'
import { TradePlanCard } from '@/components/decision/TradePlanCard'
import type { Budget, Critic, Fusion, TradePlan } from '@/types/decision'

const signal = (over: Partial<Fusion['signals'][number]> = {}): Fusion['signals'][number] => ({
  key: 'technical',
  label: 'Technical trend',
  direction: 0.6,
  strength: 0.8,
  confidence: 0.9,
  detail: 'Strong bullish, ADX 28.4',
  evidence: [],
  available: true,
  stale: false,
  unavailable_reason: null,
  word: 'bullish',
  ...over,
})

const fusion: Fusion = {
  symbol: 'TESTCO.NS',
  score: 31.4,
  label: 'bullish',
  signals: [
    signal(),
    signal({ key: 'volume', label: 'Volume confirmation', direction: -0.46, detail: '0.54x the 20-day average; volume does not confirm the move' }),
    signal({
      key: 'news',
      label: 'News sentiment',
      available: false,
      direction: 0,
      strength: 0,
      confidence: 0,
      detail: '',
      unavailable_reason: 'no news item was retrieved for this company',
    }),
  ],
  agreements: ['Trend, momentum and structure point the same way.'],
  conflicts: [
    {
      key: 'trend_vs_volume',
      headline: 'Rising price on unconvincing volume',
      detail: 'A move the market is not participating in is more easily reversed.',
      severity: 'high',
      signals: ['technical', 'volume'],
    },
  ],
  vetoes: [
    {
      key: 'breakout_without_volume',
      headline: 'Breakout without volume confirmation',
      detail: 'A break the market did not participate in is not a confirmed breakout.',
      effect: 'downgrade',
    },
  ],
  weak_evidence: [],
  missing: ['News sentiment: no news item was retrieved for this company'],
  stale: [],
  coverage: 0.95,
  weights_used: { technical: 21.1, volume: 10.5 },
  methodology: 'Ten signals weighted by role, missing signals dropped and renormalised.',
  explanation: 'Weight of evidence +31.4 on -100..+100. This is a weight of evidence, not a probability of profit.',
}

const budget: Budget = {
  symbol: 'TESTCO.NS',
  feasible: true,
  capital: 5000,
  entry_price: 250,
  entry_basis: 'the trigger price',
  shares: 20,
  capital_used: 5000,
  capital_unused: 0,
  utilisation_pct: 100,
  risk_per_share: 10,
  total_risk: 200,
  total_risk_pct_of_capital: 4,
  within_max_loss: null,
  outcomes: [
    {
      label: 'Stop reached',
      price: 240,
      assumption: 'assumes the stop is filled at the level, which a gap would not do',
      gross_pnl: -200,
      gross_pct_on_capital_used: -4,
      gross_pct_on_total_capital: -4,
      estimated_charges: 30.8,
      estimated_net_pnl: -230.8,
      estimated_net_pct_on_capital_used: -4.62,
      proceeds: 4800,
    },
    {
      label: 'Target 1 reached',
      price: 270,
      assumption: 'assumes price reaches the first target; it is a level, not a prediction',
      gross_pnl: 400,
      gross_pct_on_capital_used: 8,
      gross_pct_on_total_capital: 8,
      estimated_charges: 31.73,
      estimated_net_pnl: 368.27,
      estimated_net_pct_on_capital_used: 7.37,
      proceeds: 5400,
    },
  ],
  charges: {
    buy_value: 5000, sell_value: 5400, brokerage: 0, stt: 10.4, exchange: 0.31,
    sebi: 0.01, stamp_duty: 0.75, gst: 0.06, dp_charges: 15, slippage: 5.2,
    total: 31.73, rates_used: { stt_buy_pct: 0.1 },
    note: 'Charges are ESTIMATES built from published statutory rates.',
    estimated: true,
  },
  notes: [],
  reasons_infeasible: [],
  summary: '20 share(s) at 250.00 uses Rs 5,000.00 of Rs 5,000.00 (100.0%), leaving Rs 0.00 unused.',
  disclaimer: 'Scenario arithmetic, not a forecast. No profit is promised.',
}

const critic: Critic = {
  symbol: 'TESTCO.NS',
  verdict: 'FAIL',
  counter_thesis: 'This trade should not be taken. The break is not carrying volume.',
  concerns: [
    {
      key: 'weak_breakout_volume',
      headline: 'The break is not carrying volume',
      severity: 'critical',
      evidence: 'Volume is 0.54x its 20-day average, below the 1.5x a participated break carries.',
      failure_scenario: 'Price slips back inside the range within days.',
    },
  ],
  failure_scenarios: ['Price slips back inside the range within days.'],
  unresolved: [],
  invalidation_conditions: ['A daily close below 471.58.'],
  checks_performed: ['Is a setup present and live?', 'Is the stock overextended?'],
  checks_skipped: ['Liquidity (average traded value was not available)'],
  better_alternative_note: 'This engine evaluates one symbol, so it cannot say whether a better candidate exists.',
}

const plan: TradePlan = {
  symbol: 'TESTCO.NS',
  name: 'TestCo Industries',
  exchange: 'NSE',
  sector: 'IT',
  generated_at: '2026-11-29T12:00:00Z',
  as_of: '2026-11-29',
  decision: 'WAIT_FOR_CONFIRMATION',
  decision_definition: 'A setup exists and specific named conditions must be met.',
  decision_rationale: 'The plan validates but the setup is TRIGGERED, not CONFIRMED.',
  setup_name: 'Pullback in an uptrend',
  setup_status: 'TRIGGERED',
  setup_quality: 'high',
  opportunity_score: 76,
  technical_score: 61.2,
  fused_signal: 21.8,
  fundamental_assessment: 'Quality 82/100 (strong); revenue growth +14.9%',
  news_assessment: '1 event(s) from 1 article(s): 1 positive, 0 negative.',
  market_regime: 'Bullish Market',
  actionable_now: false,
  entry_zone_low: 174.75,
  entry_zone_high: 179.84,
  entry_trigger: 'Consider entry only on a close back above the prior session high.',
  entry_rationale: 'The trigger is the support zone.',
  confirmation_conditions: ['A candle that closes higher with momentum turning up.'],
  stop_loss: 173.81,
  stop_rationale: 'The stop sits at 173.81, 0.5 ATR below the support zone.',
  target1: 186.38,
  target2: 192.27,
  target_rationale: 'The first target is 186.38, the next resistance zone.',
  invalidation: ['A close below 175.63 voids the setup.'],
  risk_per_share: 3.49,
  reward_per_share: 9.08,
  risk_reward: 2.6,
  risk_reward_worst_fill: 1.08,
  risk_pct: 1.97,
  reward_pct: 5.12,
  reward_pct_t2: 8.4,
  meets_risk_reward_threshold: true,
  risk_reward_summary: 'Entry 177.30, stop 173.81, target 186.38. Ratio 2.60:1.',
  bullish_evidence: ['Technical trend: Strong bullish'],
  bearish_evidence: [],
  fundamental_strengths: ['Quality 82/100 (strong).'],
  fundamental_weaknesses: [],
  catalysts: ['TestCo bags Rs 1,200 crore order'],
  news: [],
  event_risks: [],
  signal_conflicts: [],
  counter_thesis: 'The case against this trade: the ratio depends on the fill.',
  critic_verdict: 'PASS',
  failure_scenarios: ['A fill at the top of the zone leaves a thinner trade.'],
  major_concerns: [],
  budget,
  why_worth_considering: ['Pullback in an uptrend is triggered on this chart.'],
  why_it_might_fail: ['The ratio depends on the fill.'],
  what_must_happen_next: ['A candle that closes higher with momentum turning up.'],
  waiting_or_entering: 'The setup is TRIGGERED, not CONFIRMED. Waiting costs nothing.',
  data_limitations: [],
  missing_information: ['Relative strength: the benchmark comparison could not be computed'],
  reasoning: {},
  ai_status: 'AI interpretation is not active.',
  ai_summary: null,
  notice: 'A research trade plan. No profit is promised. Not investment advice.',
}

describe('DecisionBanner', () => {
  it('shows the decision word prominently', () => {
    render(<DecisionBanner decision="STRONG_CANDIDATE" />)
    expect(screen.getByRole('heading', { name: 'Strong candidate' })).toBeInTheDocument()
  })

  it('distinguishes a rejection from a no-trade', () => {
    render(<DecisionBanner decision="REJECTED" />)
    expect(screen.getByRole('heading', { name: 'Rejected' })).toBeInTheDocument()
  })

  it('says when a decision is not actionable', () => {
    render(<DecisionBanner decision="WAIT_FOR_CONFIRMATION" actionable={false} />)
    expect(screen.getByText('not actionable now')).toBeInTheDocument()
  })

  it('shows an unscored opportunity as not scored rather than zero', () => {
    render(<DecisionBanner decision="NO_TRADE" opportunityScore={null} />)
    expect(screen.getByText('not scored')).toBeInTheDocument()
    expect(screen.queryByText(/opportunity 0/)).not.toBeInTheDocument()
  })

  it('renders the notice when one is supplied', () => {
    render(<DecisionBanner decision="CANDIDATE" notice="Not investment advice." />)
    expect(screen.getByText('Not investment advice.')).toBeInTheDocument()
  })
})

describe('SignalGrid', () => {
  it('shows the fused score and the coverage', () => {
    render(<SignalGrid fusion={fusion} />)
    expect(screen.getByText(/\+31\.4 · bullish/)).toBeInTheDocument()
    expect(screen.getByText('95% of weighting read')).toBeInTheDocument()
  })

  it('shows an unreadable signal as not measured with its reason', () => {
    render(<SignalGrid fusion={fusion} />)
    expect(screen.getByText('not measured')).toBeInTheDocument()
    expect(screen.getByText(/no news item was retrieved/)).toBeInTheDocument()
  })

  it('shows conflicts and vetoes separately', () => {
    render(<SignalGrid fusion={fusion} />)
    expect(screen.getByText('Where they disagree')).toBeInTheDocument()
    expect(screen.getByText('Veto rules that fired')).toBeInTheDocument()
    expect(screen.getByText('Rising price on unconvincing volume')).toBeInTheDocument()
  })

  it('publishes the methodology rather than hiding the weighting', () => {
    render(<SignalGrid fusion={fusion} />)
    expect(screen.getByText(/weighted by role/)).toBeInTheDocument()
  })
})

describe('TradePlanCard', () => {
  it('shows the levels and the ratio', () => {
    render(<TradePlanCard plan={plan} />)
    expect(screen.getByText('173.81')).toBeInTheDocument()
    expect(screen.getByText('186.38')).toBeInTheDocument()
    expect(screen.getByText('2.60:1')).toBeInTheDocument()
  })

  it('shows the worst-fill ratio beside the headline one', () => {
    render(<TradePlanCard plan={plan} />)
    expect(screen.getByText(/1\.08:1 at the worst fill/)).toBeInTheDocument()
  })

  it('states the entry as a condition rather than an instruction', () => {
    render(<TradePlanCard plan={plan} />)
    expect(screen.getByText(/Consider entry only on a close/)).toBeInTheDocument()
  })

  it('shows what invalidates the trade', () => {
    render(<TradePlanCard plan={plan} />)
    expect(screen.getByText('What invalidates this trade')).toBeInTheDocument()
  })

  it('says no plan was produced rather than showing empty levels', () => {
    render(
      <TradePlanCard
        plan={{
          ...plan,
          entry_zone_low: null,
          entry_zone_high: null,
          stop_loss: null,
          target1: null,
          target2: null,
          entry_rationale: 'The structural stop is 16.54% away, beyond the 12% cap.',
        }}
      />,
    )
    expect(screen.getByText('No trade plan was produced')).toBeInTheDocument()
    expect(screen.getByText(/beyond the 12% cap/)).toBeInTheDocument()
  })
})

describe('BudgetPanel', () => {
  it('keeps gross, charges and net in separate columns', () => {
    render(<BudgetPanel budget={budget} />)
    expect(screen.getByText('Gross')).toBeInTheDocument()
    expect(screen.getByText('Est. charges')).toBeInTheDocument()
    expect(screen.getByText('Est. net')).toBeInTheDocument()
  })

  it('shows the share count and the capital left unused', () => {
    render(<BudgetPanel budget={budget} />)
    expect(screen.getByText('20 share(s)')).toBeInTheDocument()
    expect(screen.getByText('₹0 unused')).toBeInTheDocument()
  })

  it('names the assumption behind every outcome', () => {
    render(<BudgetPanel budget={budget} />)
    expect(screen.getByText(/which a gap would not do/)).toBeInTheDocument()
    expect(screen.getByText(/a level, not a prediction/)).toBeInTheDocument()
  })

  it('carries the scenario disclaimer', () => {
    render(<BudgetPanel budget={budget} />)
    expect(screen.getByText(/No profit is promised/)).toBeInTheDocument()
  })

  it('explains an infeasible budget instead of showing an empty table', () => {
    render(
      <BudgetPanel
        budget={{ ...budget, feasible: false, reasons_infeasible: ['One share costs more than the budget.'] }}
      />,
    )
    expect(screen.getByText('No feasible position')).toBeInTheDocument()
    expect(screen.getByText('One share costs more than the budget.')).toBeInTheDocument()
  })
})

describe('CriticPanel', () => {
  it('shows the verdict and the counter-thesis', () => {
    render(<CriticPanel critic={critic} />)
    expect(screen.getByText('FAIL')).toBeInTheDocument()
    expect(screen.getByText(/This trade should not be taken/)).toBeInTheDocument()
  })

  it('shows how each concern would fail', () => {
    render(<CriticPanel critic={critic} />)
    expect(screen.getByText(/How it fails: Price slips back inside the range/)).toBeInTheDocument()
  })

  it('never hides the checks that could not run', () => {
    render(<CriticPanel critic={critic} />)
    expect(screen.getByText('Checks that could not run')).toBeInTheDocument()
    expect(screen.getByText(/average traded value was not available/)).toBeInTheDocument()
  })

  it('admits it cannot judge alternatives on its own', () => {
    render(<CriticPanel critic={critic} />)
    expect(screen.getByText(/cannot say whether a better candidate exists/)).toBeInTheDocument()
  })
})
