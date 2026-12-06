import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { BreadthPanel } from '@/components/market/BreadthPanel'
import { DataSourceBanner } from '@/components/market/DataSourceBanner'
import { IndexCard } from '@/components/market/IndexCard'
import { PriceChart } from '@/components/market/PriceChart'
import { RegimePanel } from '@/components/market/RegimePanel'
import { TooltipProvider } from '@/components/ui/tooltip'
import type {
  BreadthInfo,
  CandlePoint,
  IndexSummary,
  RegimeInfo,
  SourceInfo,
} from '@/types/market'

const source: SourceInfo = {
  name: 'Yahoo Finance',
  note: 'Unofficial, free endpoint.',
  delayed: true,
  fetched_at: '2026-11-29T10:00:00Z',
  as_of: '2026-11-28',
  as_of_note: 'Latest session: 2026-11-28 (previous trading day).',
  state: 'ok',
  coverage_pct: 90,
  failed_symbols: ['^CNXMEDIA'],
}

const regime: RegimeInfo = {
  classification: 'bull',
  label: 'Bullish Market',
  score: 0.42,
  confidence: 0.75,
  components: [
    { key: 'daily_trend', label: 'Daily index trend', score: 0.5, weight: 0.3, detail: 'x', available: true },
    { key: 'breadth', label: 'Market breadth', score: null, weight: 0.25, detail: 'No data available.', available: false },
  ],
  posture: 'selective',
  posture_label: 'SELECTIVE',
  posture_detail: 'Opportunities exist but need stronger confirmation.',
  volatility_override: false,
  evidence: ['Daily index trend scores +0.50.'],
  limitations: ['All inputs are end-of-day.'],
  weights: { daily_trend: 0.3, weekly_trend: 0.25, breadth: 0.25, sector_participation: 0.2 },
}

const candles: CandlePoint[] = Array.from({ length: 40 }, (_, i) => ({
  d: `2026-10-${String((i % 28) + 1).padStart(2, '0')}`,
  o: 100 + i,
  h: 101 + i,
  l: 99 + i,
  c: 100 + i,
  v: 1000,
}))

describe('DataSourceBanner', () => {
  it('always labels the data as delayed and names the session', () => {
    render(<DataSourceBanner source={source} />)
    expect(screen.getByText('Delayed')).toBeInTheDocument()
    expect(screen.getByText(/Latest session: 2026-11-28/)).toBeInTheDocument()
  })

  it('discloses partial coverage and which symbols failed', () => {
    render(<DataSourceBanner source={source} />)
    expect(screen.getByText(/90% of symbols returned data/)).toBeInTheDocument()
    expect(screen.getByText(/\^CNXMEDIA/)).toBeInTheDocument()
  })
})

describe('RegimePanel', () => {
  it('shows the classification, posture and score', () => {
    render(<TooltipProvider><RegimePanel regime={regime} /></TooltipProvider>)
    expect(screen.getByText('Bullish Market')).toBeInTheDocument()
    expect(screen.getByText('SELECTIVE')).toBeInTheDocument()
    expect(screen.getByText(/score \+0\.42/)).toBeInTheDocument()
  })

  it('states that the posture is not a trading signal', () => {
    render(<TooltipProvider><RegimePanel regime={regime} /></TooltipProvider>)
    expect(screen.getByText(/not a buy or sell signal/i)).toBeInTheDocument()
  })

  it('marks components with no data rather than scoring them zero', () => {
    render(<TooltipProvider><RegimePanel regime={regime} /></TooltipProvider>)
    expect(screen.getByText('No data')).toBeInTheDocument()
  })
})

describe('IndexCard', () => {
  const base: IndexSummary = {
    key: 'nifty50', name: 'NIFTY 50', symbol: '^NSEI', available: true,
    unavailable_reason: null, last_close: 24500.5, previous_close: 24400,
    change: 100.5, change_pct: 0.41, day_high: 24550, day_low: 24380,
    as_of: '2026-11-28', trend: null, weekly_trend: null,
    history: candles, weekly_history: [],
  }

  it('renders the price and change', () => {
    render(<IndexCard index={base} />)
    expect(screen.getByText('NIFTY 50')).toBeInTheDocument()
    expect(screen.getByText(/\+0\.41%/)).toBeInTheDocument()
  })

  it('shows no number at all when the index is unavailable', () => {
    render(
      <IndexCard
        index={{ ...base, available: false, unavailable_reason: 'No data returned for ^NSEI.' }}
      />,
    )
    expect(screen.getByText(/No data returned/)).toBeInTheDocument()
    expect(screen.queryByText(/24,500/)).not.toBeInTheDocument()
  })
})

describe('BreadthPanel', () => {
  const breadth: BreadthInfo = {
    advancing: 60, declining: 35, unchanged: 5, advance_decline_ratio: 1.714,
    pct_above_ema: { ema20: 55, ema50: 62, ema200: null },
    new_52w_highs: 8, new_52w_lows: 3,
    participation: 'healthy', participation_label: 'Healthy', score: 0.24,
    universe_name: 'NIFTY 100', universe_size: 100, symbols_with_data: 97,
    universe_is_fallback: false, universe_as_of: null,
    unavailable: ['Percent above EMA200: not enough history.'],
    evidence: [],
  }

  it('renders counts and the participation verdict', () => {
    render(<BreadthPanel breadth={breadth} />)
    expect(screen.getByText('60 advancing')).toBeInTheDocument()
    expect(screen.getByText('Healthy')).toBeInTheDocument()
  })

  it('shows unavailable for a metric with no data instead of 0%', () => {
    render(<BreadthPanel breadth={breadth} />)
    expect(screen.getByText('unavailable')).toBeInTheDocument()
    expect(screen.queryByText('0.0%')).not.toBeInTheDocument()
  })

  it('discloses that breadth is computed, not fed from an exchange', () => {
    render(<BreadthPanel breadth={breadth} />)
    expect(screen.getByText(/No exchange breadth feed is used/i)).toBeInTheDocument()
  })
})

describe('PriceChart', () => {
  it('draws nothing when there is too little history', () => {
    render(<PriceChart candles={candles.slice(0, 1)} />)
    expect(screen.getByText(/Not enough price history/i)).toBeInTheDocument()
  })

  it('renders an accessible chart with real history', () => {
    render(<PriceChart candles={candles} />)
    expect(screen.getByRole('img')).toBeInTheDocument()
  })
})

describe('routing', () => {
  it('market intelligence is reachable from the nav config', async () => {
    const { NAV_MODULES } = await import('@/config/navigation')
    const market = NAV_MODULES.find((m) => m.path === '/market-intelligence')
    expect(market?.available).toBe(true)
  })
})

// MemoryRouter is required by IndexCard's links in some paths.
describe('smoke', () => {
  it('renders an index card inside a router', () => {
    render(
      <MemoryRouter>
        <IndexCard
          index={{
            key: 'x', name: 'X', symbol: '^X', available: true, unavailable_reason: null,
            last_close: 1, previous_close: 1, change: 0, change_pct: 0, day_high: 1, day_low: 1,
            as_of: '2026-11-28', trend: null, weekly_trend: null, history: candles, weekly_history: [],
          }}
        />
      </MemoryRouter>,
    )
    expect(screen.getByText('X')).toBeInTheDocument()
  })
})
