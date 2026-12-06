import { render, screen, within } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { CandidateDetail } from '@/components/scanner/CandidateDetail'
import { CandidateTable } from '@/components/scanner/CandidateTable'
import { ScoreBadge } from '@/components/scanner/ScoreBadge'
import { TooltipProvider } from '@/components/ui/tooltip'
import type { CandidateInfo } from '@/types/scanner'

const candidate: CandidateInfo = {
  rank: 1,
  symbol: 'LEADER.NS',
  name: 'Leader Ltd',
  mark: null,
  score: {
    total: 82.4,
    components: [
      { key: 'trend_strength', label: 'Trend strength', value: 0.9, weight: 0.2, contribution: 18, detail: 'Trend score +0.80.' },
      { key: 'liquidity', label: 'Liquidity', value: null, weight: 0.1, contribution: null, detail: 'Traded value unavailable.' },
    ],
    positives: ['Trend strength: Trend score +0.80.'],
    concerns: ['ATR 5.40% means a wide stop is required.'],
    data_quality: 0.92,
    coverage: 0.9,
    disclaimer: 'A screening score, not a probability of profit.',
  },
  criteria: [
    { key: 'uptrend', label: 'Established uptrend', passed: true, detail: 'Trend is Bullish.', required: true },
    { key: 'rsi', label: 'RSI not extreme', passed: null, detail: 'RSI could not be calculated.', required: false },
  ],
  metrics: {
    symbol: 'LEADER.NS', name: 'Leader Ltd', price: 1234.5, previous_close: 1200, change_pct: 2.88,
    returns: { '1w': 3.1, '1m': 8.2 }, ema20: 1200, ema50: 1150, ema200: null,
    trend: 'bullish', trend_label: 'Bullish', trend_score: 0.8, structure: 'higher_highs_higher_lows',
    ema_aligned: true, above_ema20: true, above_ema50: true, above_ema200: null,
    rsi14: 64.2, momentum_pct: 7.5, atr14: 30, atr_pct: 5.4, hist_vol_pct: 28.1, daily_range_pct: 2.2,
    volume: 900000, avg_volume20: 500000, relative_volume: 1.8, avg_traded_value20: 600000000,
    relative_strength: { '1m': 6.4 }, high_52w: 1300, low_52w: 800, pct_from_52w_high: -5.0,
    nearest_resistance: 1300, nearest_support: 1150,
    distance_to_resistance_pct: 5.3, distance_to_support_pct: -6.8,
    pullback_from_recent_high_pct: -3.1,
    as_of: '2026-11-28', bars_available: 300, source: 'Yahoo Finance',
    missing: ['EMA200: fewer than 200 bars of history.'],
  },
}

describe('ScoreBadge', () => {
  it('shows the score', () => {
    render(<TooltipProvider><ScoreBadge score={82.4} /></TooltipProvider>)
    expect(screen.getByText('82')).toBeInTheDocument()
  })

  it('says "not scored" rather than 0 when there is no score', () => {
    render(<TooltipProvider><ScoreBadge score={null} /></TooltipProvider>)
    expect(screen.getByText('not scored')).toBeInTheDocument()
    expect(screen.queryByText('0')).not.toBeInTheDocument()
  })
})

describe('CandidateTable', () => {
  it('renders a row per candidate with rank and symbol', () => {
    render(<TooltipProvider><CandidateTable candidates={[candidate]} onSelect={vi.fn()} /></TooltipProvider>)
    expect(screen.getByText('LEADER')).toBeInTheDocument()
    expect(screen.getByText('Leader Ltd')).toBeInTheDocument()
  })

  it('calls back when a row is chosen', async () => {
    const onSelect = vi.fn()
    render(<TooltipProvider><CandidateTable candidates={[candidate]} onSelect={onSelect} /></TooltipProvider>)
    screen.getByText('LEADER').closest('tr')!.click()
    expect(onSelect).toHaveBeenCalledWith(candidate)
  })

  it('column headers are sortable buttons', () => {
    render(<TooltipProvider><CandidateTable candidates={[candidate]} onSelect={vi.fn()} /></TooltipProvider>)
    expect(screen.getByRole('button', { name: /Score/ })).toBeInTheDocument()
  })
})

describe('CandidateDetail', () => {
  function renderDetail() {
    return render(
      <TooltipProvider>
        <CandidateDetail candidate={candidate} profileName="Momentum Breakout" dataAsOf="2026-11-28" />
      </TooltipProvider>,
    )
  }

  it('shows the score breakdown with weights and contributions', () => {
    renderDetail()
    expect(screen.getByText('Score breakdown')).toBeInTheDocument()
    expect(screen.getByText('Trend strength')).toBeInTheDocument()
    expect(screen.getByText('+18.0')).toBeInTheDocument()
  })

  it('marks a component with no data instead of scoring it zero', () => {
    renderDetail()
    expect(screen.getByText('no data')).toBeInTheDocument()
  })

  it('lists positives and concerns separately', () => {
    renderDetail()
    const positives = screen.getByText('Positive factors').closest('section')!
    expect(within(positives).getByText(/Trend score/)).toBeInTheDocument()
    const concerns = screen.getByText('Concerns').closest('section')!
    expect(within(concerns).getByText(/wide stop/)).toBeInTheDocument()
  })

  it('never calls the score a probability', () => {
    renderDetail()
    expect(screen.getByText(/not a probability of profit/)).toBeInTheDocument()
  })

  it('shows unavailable metrics as unavailable, not as numbers', () => {
    renderDetail()
    expect(screen.getAllByText('unavailable').length).toBeGreaterThan(0)
    expect(screen.getByText(/EMA200: fewer than 200 bars/)).toBeInTheDocument()
  })

  it('records which criteria could not be evaluated', () => {
    renderDetail()
    expect(screen.getByText(/RSI could not be calculated/)).toBeInTheDocument()
  })

  it('states the data session and profile used', () => {
    renderDetail()
    expect(screen.getByText(/Momentum Breakout/)).toBeInTheDocument()
    expect(screen.getByText(/2026-11-28/)).toBeInTheDocument()
  })
})
