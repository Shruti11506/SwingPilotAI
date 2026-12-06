import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import { Progress } from '@/components/ui/progress'
import { Sparkline } from '@/components/ui/sparkline'
import { TabBar } from '@/components/ui/tabs'
import { Sidebar } from '@/components/layout/Sidebar'
import { AppShell } from '@/components/layout/AppShell'
import { TooltipProvider } from '@/components/ui/tooltip'
import { ModuleGrid } from '@/components/overview/ModuleGrid'
import { NAV_MODULES } from '@/config/navigation'

describe('Progress', () => {
  it('reports real counts to assistive tech', () => {
    render(<Progress value={1} max={10} label="Steps completed" />)
    const bar = screen.getByRole('progressbar')
    expect(bar).toHaveAttribute('aria-valuenow', '1')
    expect(bar).toHaveAttribute('aria-valuemax', '10')
    expect(screen.getByText('1 of 10')).toBeInTheDocument()
  })
})

describe('Sparkline', () => {
  it('draws nothing until at least two real samples exist', () => {
    render(<Sparkline points={[{ value: 12, at: new Date() }]} />)
    expect(screen.getByText(/Collecting samples/i)).toBeInTheDocument()
    expect(screen.queryByRole('img')).not.toBeInTheDocument()
  })

  it('plots measured samples and labels the latest value', () => {
    const now = new Date()
    render(
      <Sparkline
        points={[
          { value: 10, at: now },
          { value: 30, at: new Date(now.getTime() + 1000) },
        ]}
      />,
    )
    expect(screen.getByRole('img')).toBeInTheDocument()
    expect(screen.getByText(/30 ms/)).toBeInTheDocument()
    expect(screen.getByText(/min 10 \/ max 30/)).toBeInTheDocument()
  })
})

describe('ModuleGrid', () => {
  it('shows every area as a card', () => {
    render(
      <MemoryRouter>
        <ModuleGrid />
      </MemoryRouter>,
    )
    for (const m of NAV_MODULES) {
      expect(screen.getByText(m.label)).toBeInTheDocument()
    }
  })

  it('offers a search box and status filters', () => {
    render(
      <MemoryRouter>
        <ModuleGrid />
      </MemoryRouter>,
    )
    expect(screen.getByLabelText('Search modules')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Ready now' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: `All ${NAV_MODULES.length}` })).toBeInTheDocument()
  })
})

describe('TabBar', () => {
  it('marks the active tab selected and switches tabs on click', () => {
    const onChange = vi.fn()
    render(
      <TabBar
        tabs={[
          { id: 'one', label: 'First Tab' },
          { id: 'two', label: 'Second Tab' },
        ]}
        active="one"
        onChange={onChange}
      />,
    )

    const first = screen.getByRole('tab', { name: 'First Tab' })
    const second = screen.getByRole('tab', { name: 'Second Tab' })
    expect(first).toHaveAttribute('aria-selected', 'true')
    expect(second).toHaveAttribute('aria-selected', 'false')

    fireEvent.click(second)
    expect(onChange).toHaveBeenCalledWith('two')
  })
})

describe('Sidebar hover behavior', () => {
  it('contracts when away and expands when hovered in AppShell', () => {
    window.localStorage.removeItem('swingpilot.sidebar.pinned')
    render(
      <MemoryRouter>
        <AppShell />
      </MemoryRouter>,
    )

    const desktopNav = screen.getAllByRole('navigation', { name: 'Main navigation' })[0]
    expect(desktopNav.className).toContain('w-sidebar-collapsed')

    fireEvent.mouseEnter(desktopNav.parentElement!)
    expect(desktopNav.className).toContain('w-sidebar')
    expect(desktopNav.className).not.toContain('w-sidebar-collapsed')

    fireEvent.mouseLeave(desktopNav.parentElement!)
    expect(desktopNav.className).toContain('w-sidebar-collapsed')
  })

  it('applies hover highlight styling to inactive sidebar tabs', () => {
    render(
      <MemoryRouter>
        <TooltipProvider>
          <Sidebar collapsed={false} onToggle={vi.fn()} />
        </TooltipProvider>
      </MemoryRouter>,
    )

    const marketLink = screen.getByRole('link', { name: /Market Intelligence/i })
    expect(marketLink.className).toContain('hover:bg-accent-soft')
    expect(marketLink.className).toContain('hover:border-accent/40')
  })
})
