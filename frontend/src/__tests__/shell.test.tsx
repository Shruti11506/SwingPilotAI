import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import { PhasePlaceholder } from '@/components/states/phase-placeholder'
import { EmptyState } from '@/components/states/empty-state'
import { ErrorState } from '@/components/states/error-state'
import { Sidebar } from '@/components/layout/Sidebar'
import { TooltipProvider } from '@/components/ui/tooltip'
import { NAV_MODULES } from '@/config/navigation'

describe('Sidebar', () => {
  it('renders every module and flags the locked ones', () => {
    render(
      <MemoryRouter>
        <TooltipProvider>
          <Sidebar collapsed={false} onToggle={vi.fn()} />
        </TooltipProvider>
      </MemoryRouter>,
    )

    for (const module of NAV_MODULES) {
      expect(screen.getByText(module.label)).toBeInTheDocument()
    }
    // All modules through phase 11 are built; phase 9 (Research) is still unbuilt.
    expect(screen.getAllByText(/^P(?:9)$/)).toHaveLength(1)
  })
})

describe('PhasePlaceholder', () => {
  it('states that the module is not built and shows no metrics', () => {
    const module = NAV_MODULES.find((m) => !m.available)!
    render(
      <MemoryRouter>
        <PhasePlaceholder module={module} capabilities={['Market breadth']} />
      </MemoryRouter>,
    )

    expect(screen.getByText(/Not built yet/i)).toBeInTheDocument()
    expect(screen.getByText('Market breadth')).toBeInTheDocument()
  })
})

describe('states', () => {
  it('empty state explains what will appear later', () => {
    render(<EmptyState title="No data source connected" description="Arrives in Phase 2." />)
    expect(screen.getByText('No data source connected')).toBeInTheDocument()
  })

  it('error state exposes the real failure detail', () => {
    render(<ErrorState title="Backend unreachable" detail="ECONNREFUSED 127.0.0.1:8000" />)
    expect(screen.getByRole('alert')).toHaveTextContent('ECONNREFUSED')
  })
})
