import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { CombinedPanel } from '@/components/research/CombinedPanel'
import { EventsTimeline } from '@/components/research/EventsTimeline'
import { MetricGrid } from '@/components/research/MetricGrid'
import { NewsPanel } from '@/components/research/NewsPanel'
import { QualityBreakdown } from '@/components/research/QualityBreakdown'
import { RedFlagList } from '@/components/research/RedFlagList'
import { SeriesChart } from '@/components/research/SeriesChart'
import { ValuationPanel } from '@/components/research/ValuationPanel'
import type {
  CombinedIntelligence,
  EventsFeed,
  Metric,
  NewsFeed,
  Quality,
  RedFlags,
  Valuation,
} from '@/types/research'

const metrics: Record<string, Metric> = {
  net_margin: {
    key: 'net_margin', label: 'Net margin', value: 14, unit: '%', period: 'FY2025',
    reason: null, direction: null, inputs: {},
  },
  roce: {
    key: 'roce', label: 'Return on capital employed', value: null, unit: '%', period: 'FY2025',
    reason: 'not reported: current_liabilities', direction: null, inputs: {},
  },
}

const quality: Quality = {
  symbol: 'TESTCO.NS', score: 77.8, band: 'strong',
  components: [
    {
      key: 'profitability', label: 'Profitability', score: 76, weight: 20,
      detail: 'Margins are above the sector floor.',
      signals: [{ key: 'net_margin', label: 'Net margin', score: 80, detail: 'Net margin 14.00% (FY2025)', value: 14, unit: '%' }],
    },
    {
      key: 'cash_flow_quality', label: 'Cash-flow quality', score: null, weight: 15,
      detail: 'No cash-flow statement was returned.',
      signals: [{ key: 'cash_conversion', label: 'Cash conversion', score: null, detail: 'not reported', value: null, unit: 'x' }],
    },
  ],
  positives: ['Net margin: Net margin 14.00% (FY2025)'],
  negatives: [],
  missing_data: ['Cash-flow quality'],
  explanation: 'Scored on five of six components.',
  coverage: 0.85, confidence: 'high',
  weights: { profitability: 20, cash_flow_quality: 15 },
  disclaimer: 'A screening score computed from retrieved financial statements. It is not a probability of profit.',
  period_label: 'FY2025', statement_kind: 'annual', narrative: 'Quality is strong on the measured components.',
}

const redFlags: RedFlags = {
  symbol: 'TESTCO.NS',
  flags: [
    {
      key: 'high_debt', label: 'High debt', severity: 'HIGH',
      explanation: 'Debt to equity is 3.00x in FY2025.', period: 'FY2025',
      metrics: { debt_to_equity: 3, equity: null },
      confidence: 'high', data_limitations: null,
    },
  ],
  checks_performed: ['Debt to equity', 'Interest coverage'],
  checks_skipped: [
    { key: 'promoter_holding_decline', label: 'Significant promoter holding decline', reason: 'No free structured source exposes it.' },
  ],
  counts: { HIGH: 1, MEDIUM: 0, LOW: 0 },
  highest_severity: 'HIGH',
  summary: '1 flag raised from 2 checks. 1 check could not run.',
  statement_kind: 'annual', period_label: 'FY2025', narrative: 'Leverage is the main concern.',
}

const valuation: Valuation = {
  symbol: 'TESTCO.NS',
  multiples: [
    { key: 'pe', label: 'P/E (trailing)', value: null, band: null, basis: null, reason: 'trailing EPS is -5.00, so a loss-making company has no meaningful earnings multiple.', inputs: {} },
    { key: 'pb', label: 'P/B', value: 4, band: 'elevated', basis: 'provider-reported', reason: null, inputs: {} },
  ],
  market_cap: 70_000_000_000, market_cap_band: 'small cap (approx)',
  peers: [
    { key: 'pe', label: 'P/E (trailing)', subject: null, peer_median: null, peer_count: 2, position: null, reason: 'only 2 peers had this multiple; at least 3 are needed', peers_used: [] },
  ],
  historical: [
    { key: 'historical_pe', label: 'P/E at past period ends', samples: [], current: null, sample_median: null, position: null, reason: 'needs daily price history, which was not supplied to this call', limitation: null },
  ],
  risks: [], observations: [], limitations: ['market capitalisation not reported by the provider'],
  summary: 'Valuation on P/B 4.0 (elevated).', source: 'Yahoo Finance', narrative: '',
}

const article = (title: string, id: string) => ({
  id, title, url: `https://example.invalid/${id}`, provider_name: 'Test Wire',
  summary: null, published_at: '2026-11-28T09:30:00Z', retrieved_at: '2026-11-29T09:30:00Z',
  source_tier: 'established_outlet', content_type: 'STORY', tickers: ['TESTCO.NS'],
  source: 'test', age_hours: 6,
})

const newsFeed: NewsFeed = {
  symbol: 'TESTCO.NS',
  events: [
    {
      key: 'g1',
      representative: {
        article: article('TestCo bags Rs 1,200 crore order from NHAI', 'a1'),
        classification: { category: 'orders_contracts', label: 'Order or contract', confidence: 'high', score: 8, runner_up: null, runner_up_score: 0, matched: ['order'], detail: 'Matched order.' },
        sentiment: 'POSITIVE', impact: 'HIGH', horizon: 'MEDIUM-TERM',
        catalyst_or_risk: 'potential catalyst', company_relevance: 'primary subject',
        confidence: 'high', source_reliability: 'Established news outlet',
        explanation: 'An order of this size is material against revenue.',
        amounts: [], materiality: { amount: 12e9, currency: 'INR', revenue_share_pct: 120, market_cap_share_pct: null, execution_years: 3, annualised_revenue_share_pct: 40, band: 'HIGH', reason: null, detail: 'Stated figure 1,200 crore; 120.0% of annual revenue.' },
        market_reaction: { measured: false, move_pct: null, sessions: null, already_reacted: null, reason: 'no trading session has closed since publication', detail: '' },
        direction_cues: {},
      },
      source_count: 2, corroborated: true, best_tier: 'established_outlet',
      attribution: { 'Test Wire': 'TestCo bags Rs 1,200 crore order from NHAI' },
      reasons: ['titles overlap 71% and share the figure 1200'],
      summary: 'Carried by 2 items. Counted once.',
      members: [article('TestCo bags Rs 1,200 crore order from NHAI', 'a1'), article('TestCo wins Rs 1,200 crore NHAI order', 'a2')],
    },
  ],
  article_count: 2, unique_events: 1, duplicates_removed: 1,
  sentiment_counts: { POSITIVE: 1 }, impact_counts: { HIGH: 1 },
  providers_tried: ['yahoo_news'], providers_failed: {},
  source: 'merged', retrieved_at: '2026-11-29T09:30:00Z', unavailable_reason: null,
  dedupe_note: '2 articles collapsed into 1 event.', narrative: 'One material order win.',
}

const events: EventsFeed = {
  symbol: 'TESTCO.NS',
  upcoming: [
    {
      event: { kind: 'earnings', event_date: '2026-12-05', title: 'Quarterly results', status: 'estimated', detail: null, amount: null, source: 'Yahoo Finance' },
      importance: 'HIGH', days_away: 6, timing: 'in 6 day(s)',
      potential_catalyst: 'Results can reprice the stock in either direction.',
      potential_risk: 'A gap through a stop level is possible.',
      note: 'Date is the provider estimate.',
    },
  ],
  past: [],
  unsupported: { board_meeting: 'Board-meeting intimations are exchange filings; no free structured feed exposes them.' },
  errors: {}, source: 'Yahoo Finance', retrieved_at: '2026-11-29T09:30:00Z',
  summary: 'One dated event ahead.', unavailable_reason: null,
  event_risk_within_days: 6, news_derived: [],
}

const combined: CombinedIntelligence = {
  symbol: 'TESTCO.NS', name: 'TestCo Industries',
  technical: {
    status: null, trend: null, momentum: null, volume: null, structure: null, volatility: null,
    support: [], resistance: [], score: null, score_band: null, setup_conclusion: null,
    valid_setups: [], entry_context: [], invalidation: [], cannot_calculate: [],
    as_of: null, unavailable_reason: 'no price history was fetched for this symbol',
  },
  fundamental: {
    quality_score: 77.8, quality_band: 'strong', revenue_growth: 14.9, profit_growth: 25,
    operating_margin: 20, net_margin: 14, roe: 20, roce: 20, debt_to_equity: 0.29,
    cash_conversion: 1.14, valuation_summary: 'Valuation on P/B 4.0 (elevated).',
    red_flag_counts: { HIGH: 0, MEDIUM: 0, LOW: 1 }, high_severity_flags: [],
    period_label: 'FY2025', statement_kind: 'annual', missing: [], unavailable_reason: null,
  },
  news: {
    event_count: 1, article_count: 2, sentiment_counts: { POSITIVE: 1 }, impact_counts: { HIGH: 1 },
    positive_catalysts: ['TestCo bags Rs 1,200 crore order from NHAI [HIGH impact]'],
    negative_catalysts: [], high_impact: ['TestCo bags Rs 1,200 crore order'],
    upcoming_events: ['Quarterly results in 6 day(s)'], event_risk_within_days: 6,
    unavailable_reason: null, note: '2 articles collapsed into 1 event.',
  },
  alignments: [
    {
      key: 'event_risk', kind: 'caution', headline: 'Corporate event ahead',
      detail: 'A high-importance corporate event is 6 day(s) away.', views: ['news'],
    },
  ],
  data_gaps: ['technical analysis: no price history was fetched for this symbol'],
  generated_at: '2026-11-29T09:30:00Z',
  notice: 'Combined research intelligence, not a trade decision. No buy, sell or hold verdict is produced.',
  narrative: 'Financials are strong; the chart could not be read.',
}

describe('MetricGrid', () => {
  it('shows a figure with its period', () => {
    render(<MetricGrid metrics={metrics} keys={['net_margin']} />)
    expect(screen.getByText('14.0%')).toBeInTheDocument()
    expect(screen.getByText('FY2025')).toBeInTheDocument()
  })

  it('shows the reason instead of a zero when a figure is missing', () => {
    render(<MetricGrid metrics={metrics} keys={['roce']} />)
    expect(screen.getByText(/not reported: current_liabilities/)).toBeInTheDocument()
    expect(screen.queryByText('0.0%')).not.toBeInTheDocument()
  })

  it('skips keys the bundle does not carry', () => {
    render(<MetricGrid metrics={metrics} keys={['not_a_metric']} />)
    expect(screen.getByText(/None of these figures were returned/)).toBeInTheDocument()
  })
})

describe('QualityBreakdown', () => {
  it('shows the score, the band and the disclaimer', () => {
    render(<QualityBreakdown quality={quality} />)
    expect(screen.getByText(/78/)).toBeInTheDocument()
    expect(screen.getByText('strong')).toBeInTheDocument()
    expect(screen.getByText(/not a probability of profit/)).toBeInTheDocument()
  })

  it('marks an unscored component as not scored rather than zero', () => {
    render(<QualityBreakdown quality={quality} />)
    expect(screen.getAllByText(/not scored/).length).toBeGreaterThan(0)
  })

  it('lists what was not measured', () => {
    render(<QualityBreakdown quality={quality} />)
    expect(screen.getByText('Not measured')).toBeInTheDocument()
  })
})

describe('RedFlagList', () => {
  it('shows a flag with its severity and inputs', () => {
    render(<RedFlagList redFlags={redFlags} />)
    expect(screen.getByText('High debt')).toBeInTheDocument()
    expect(screen.getByText('HIGH')).toBeInTheDocument()
    expect(screen.getByText(/debt_to_equity: 3.00/)).toBeInTheDocument()
  })

  it('never hides the checks that could not run', () => {
    render(<RedFlagList redFlags={redFlags} />)
    expect(screen.getByText('Checks that could not run')).toBeInTheDocument()
    expect(screen.getByText(/Significant promoter holding decline/)).toBeInTheDocument()
  })

  it('says that no flags is not the same as a clean company', () => {
    render(<RedFlagList redFlags={{ ...redFlags, flags: [], counts: { HIGH: 0, MEDIUM: 0, LOW: 0 }, highest_severity: null }} />)
    expect(screen.getByText(/not the same as a clean company/)).toBeInTheDocument()
  })
})

describe('ValuationPanel', () => {
  it('explains why a multiple is absent instead of printing a number', () => {
    render(<ValuationPanel valuation={valuation} />)
    expect(screen.getByText(/loss-making company has no meaningful earnings multiple/)).toBeInTheDocument()
  })

  it('says how many peers a comparison actually used', () => {
    render(<ValuationPanel valuation={valuation} />)
    expect(screen.getByText(/at least 3 are needed/)).toBeInTheDocument()
  })

  it('shows the stated limitations', () => {
    render(<ValuationPanel valuation={valuation} />)
    expect(screen.getByText(/market capitalisation not reported/)).toBeInTheDocument()
  })
})

describe('NewsPanel', () => {
  it('counts events rather than articles', () => {
    render(<NewsPanel feed={newsFeed} />)
    expect(screen.getByText('1 events')).toBeInTheDocument()
    expect(screen.getByText('2 articles')).toBeInTheDocument()
    expect(screen.getByText('1 duplicates grouped')).toBeInTheDocument()
  })

  it('shows sentiment, impact and the source tier together', () => {
    render(<NewsPanel feed={newsFeed} />)
    expect(screen.getByText('POSITIVE')).toBeInTheDocument()
    expect(screen.getByText('HIGH impact')).toBeInTheDocument()
    expect(screen.getByText(/Established news outlet/)).toBeInTheDocument()
  })

  it('says a price reaction was not measured rather than implying none', () => {
    render(<NewsPanel feed={newsFeed} />)
    expect(screen.getByText(/Price reaction not measured/)).toBeInTheDocument()
  })

  it('states that nothing was fetched when no news was retrieved', () => {
    render(
      <NewsPanel
        feed={{ ...newsFeed, events: [], article_count: 0, unique_events: 0, unavailable_reason: 'Yahoo serves no ticker news for this locale' }}
      />,
    )
    expect(screen.getByText(/no ticker news for this locale/)).toBeInTheDocument()
    expect(screen.getByText(/not the same as there being no news/)).toBeInTheDocument()
  })
})

describe('EventsTimeline', () => {
  it('shows a dated event with its importance and timing', () => {
    render(<EventsTimeline events={events} />)
    expect(screen.getByText('Quarterly results')).toBeInTheDocument()
    expect(screen.getByText('2026-12-05')).toBeInTheDocument()
    expect(screen.getByText('in 6d')).toBeInTheDocument()
  })

  it('lists the event types it cannot retrieve', () => {
    render(<EventsTimeline events={events} />)
    expect(screen.getByText('Event types this build cannot retrieve')).toBeInTheDocument()
    expect(screen.getByText(/no free structured feed exposes them/)).toBeInTheDocument()
  })

  it('does not claim an empty calendar means nothing is scheduled', () => {
    render(<EventsTimeline events={{ ...events, upcoming: [], event_risk_within_days: null }} />)
    expect(screen.getByText(/before concluding/)).toBeInTheDocument()
  })
})

describe('CombinedPanel', () => {
  it('shows the notice that it is not a trade decision', () => {
    render(<CombinedPanel combined={combined} />)
    expect(screen.getByText(/not a trade decision/)).toBeInTheDocument()
  })

  it('states why a view is unavailable instead of leaving it blank', () => {
    render(<CombinedPanel combined={combined} />)
    expect(screen.getAllByText(/no price history was fetched/).length).toBeGreaterThan(0)
  })

  it('surfaces the data gaps behind the view', () => {
    render(<CombinedPanel combined={combined} />)
    expect(screen.getByText('Data gaps behind this view')).toBeInTheDocument()
  })

  it('shows an alignment with the views it compared', () => {
    render(<CombinedPanel combined={combined} />)
    expect(screen.getByText('Corporate event ahead')).toBeInTheDocument()
    expect(screen.getByText('caution')).toBeInTheDocument()
  })
})

describe('SeriesChart', () => {
  it('renders a chart when there are values', () => {
    render(
      <SeriesChart
        title="Revenue"
        bars={[{ label: 'Revenue', points: [['FY2024', 870], ['FY2025', 1000]] }]}
      />,
    )
    expect(screen.getByRole('img', { name: /Revenue by reporting period/ })).toBeInTheDocument()
  })

  it('says so when no period could be charted', () => {
    render(<SeriesChart title="Revenue" bars={[{ label: 'Revenue', points: [] }]} />)
    expect(screen.getByText(/No periods could be charted/)).toBeInTheDocument()
  })

  it('leaves a gap for a null period rather than drawing a zero', () => {
    const { container } = render(
      <SeriesChart
        title="EBITDA"
        bars={[{ label: 'EBITDA', points: [['FY2024', null], ['FY2025', 200]] }]}
      />,
    )
    // One bar for one real value; the missing period contributes no rect.
    expect(container.querySelectorAll('rect.fill-accent').length).toBe(1)
  })
})
