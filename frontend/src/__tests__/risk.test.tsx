import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { VerdictBadge } from '@/components/risk/VerdictBadge'

describe('VerdictBadge', () => {
  it('shows the governing verdict prominently', () => {
    render(<VerdictBadge verdict="APPROVED" />)
    expect(screen.getByRole('heading', { name: 'Approved' })).toBeInTheDocument()
  })

  it('distinguishes a reduced-size approval from a plain one', () => {
    render(<VerdictBadge verdict="APPROVED_REDUCED_SIZE" />)
    expect(screen.getByRole('heading', { name: 'Approved — reduced size' })).toBeInTheDocument()
  })

  it('shows a risk-limit block as the governing outcome even over a strong Phase 6 call', () => {
    // The core Phase 7 guarantee: risk has final authority. The block is the
    // headline; the Phase 6 decision is shown only as secondary context.
    render(<VerdictBadge verdict="BLOCKED_BY_RISK_LIMIT" phase6Decision="STRONG_CANDIDATE" />)
    expect(screen.getByRole('heading', { name: 'Blocked by risk limit' })).toBeInTheDocument()
    expect(screen.getByText('Phase 6: strong candidate')).toBeInTheDocument()
  })

  it('distinguishes a rejection from a risk-limit block', () => {
    render(<VerdictBadge verdict="REJECTED" />)
    expect(screen.getByRole('heading', { name: 'Rejected' })).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Blocked by risk limit' })).not.toBeInTheDocument()
  })

  it('renders the no-profit notice when supplied', () => {
    render(
      <VerdictBadge
        verdict="APPROVED"
        notice="Risk approval is not a prediction and does not mean a trade will be profitable."
      />,
    )
    expect(screen.getByText(/does not mean a trade will be profitable/)).toBeInTheDocument()
  })

  it('shows the meaning and explanation when supplied', () => {
    render(
      <VerdictBadge
        verdict="WARNING"
        meaning="Approved, but with risks worth noting."
        explanation="Position sized down to respect the sector-exposure cap."
      />,
    )
    expect(screen.getByRole('heading', { name: 'Approved with warnings' })).toBeInTheDocument()
    expect(screen.getByText(/sector-exposure cap/)).toBeInTheDocument()
  })
})
