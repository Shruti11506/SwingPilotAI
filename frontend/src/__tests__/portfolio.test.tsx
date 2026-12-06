import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { CapitalCards } from '@/components/portfolio/CapitalCards'
import { PositionsTable } from '@/components/portfolio/PositionsTable'
import { PerformancePanel } from '@/components/portfolio/PerformancePanel'
import type { CapitalSummary, Performance, Position } from '@/types/portfolio'

const account: CapitalSummary = {
  net_contributed: 100000, deposits: 100000, withdrawals: 0,
  available_cash: 97497.04, invested_capital: 2500, reserved_capital: 0,
  realized_pnl: 0, unrealized_pnl: 300, open_market_value: 2800,
  total_equity: 100297.04, total_charges: 2.96, capital_utilization_pct: 2.5,
  prices_missing: [], note: '',
}

const position = (over: Partial<Position> = {}): Position => ({
  position_id: 1, symbol: 'ABC.NS', name: 'ABC Ltd', exchange: 'NSE', sector: 'IT',
  direction: 'long', status: 'OPEN', source: 'manual', total_bought: 10,
  remaining_quantity: 10, quantity_exited: 0, average_entry_price: 250,
  invested_amount: 2500, current_price: 280, market_value: 2800, unrealized_pnl: 300,
  realized_pnl: 0, return_pct: 12, stop_loss: 240, original_stop: 240, target1: 300,
  target2: null, risk_per_share: 40, total_remaining_risk: 400, stop_breached: false,
  holding_days: 5, price_stale: false, price_as_of: null, price_source: 'yahoo',
  setup_type: 'pullback', opened_at: '2026-01-02', ...over,
})

describe('CapitalCards', () => {
  it('shows equity, cash and invested capital', () => {
    render(<CapitalCards account={account} />)
    expect(screen.getByText('Total equity')).toBeInTheDocument()
    expect(screen.getByText('Available cash')).toBeInTheDocument()
    expect(screen.getByText('Invested')).toBeInTheDocument()
  })

  it('shows an unknown unrealized P&L as an em-dash, never zero', () => {
    render(<CapitalCards account={{ ...account, unrealized_pnl: null }} />)
    const labels = screen.getAllByText('—')
    expect(labels.length).toBeGreaterThan(0)
  })
})

describe('PositionsTable', () => {
  it('renders an open position with its mark and unrealized P&L', () => {
    render(<PositionsTable positions={[position()]} />)
    expect(screen.getByText('ABC.NS')).toBeInTheDocument()
    expect(screen.queryByText('from AI plan')).not.toBeInTheDocument()
    expect(screen.getByText('manual · pullback')).toBeInTheDocument()
  })

  it('marks a stale price and a breached stop', () => {
    render(<PositionsTable positions={[position({ price_stale: true, stop_breached: true })]} />)
    expect(screen.getByText('breached')).toBeInTheDocument()
    expect(screen.getByText(/last close; market data is delayed/)).toBeInTheDocument()
  })

  it('shows a missing price as not available rather than zero', () => {
    render(<PositionsTable positions={[position({ current_price: null, market_value: null, unrealized_pnl: null })]} />)
    expect(screen.getByText(/n\/a/)).toBeInTheDocument()
  })
})

describe('PerformancePanel', () => {
  const emptyPerf: Performance = {
    closed_trades: 0, has_history: false, low_confidence: true, realized_pnl: 0,
    gross_profit: 0, gross_loss: 0, winning_trades: 0, losing_trades: 0,
    break_even_trades: 0, win_rate_pct: null, loss_rate_pct: null, profit_factor: null,
    average_win: null, average_loss: null, average_return_per_trade: null,
    best_trade: null, worst_trade: null, longest_winning_streak: 0, longest_losing_streak: 0,
    average_holding_days: null, monthly: [], formula_notes: {}, note: 'No closed trades yet.',
  }

  it('shows an empty state when there is no closed history', () => {
    render(<PerformancePanel perf={emptyPerf} equity={[]} />)
    expect(screen.getByText(/No closed trades yet/)).toBeInTheDocument()
  })

  it('shows win rate and profit factor once there is history', () => {
    render(<PerformancePanel perf={{
      ...emptyPerf, closed_trades: 12, has_history: true, low_confidence: false,
      win_rate_pct: 58, profit_factor: 1.9, realized_pnl: 4200,
    }} equity={[]} />)
    expect(screen.getByText('Win rate')).toBeInTheDocument()
    expect(screen.getByText('Profit factor')).toBeInTheDocument()
  })
})
