import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'
import { NAV_MODULES, SYSTEM_NAV, UNIVERSE_NAV } from '@/config/navigation'

describe('navigation configuration', () => {
  it('covers all ten product areas', () => {
    expect(NAV_MODULES).toHaveLength(10)
  })

  it('maps one module to each phase', () => {
    expect(NAV_MODULES.map((m) => m.phase)).toEqual([1, 2, 3, 4, 5, 6, 7, 8, 9, 10])
  })

  it('marks only delivered modules as available', () => {
    // Phases 1-8, 10, 11 are built. Add to this list only when a phase actually ships.
    const available = NAV_MODULES.filter((m) => m.available).map((m) => m.label)
    expect(available).toEqual([
      'Overview', 'Market Intelligence', 'Stock Scanner', 'Technical Analysis',
      'Fundamental & News', 'AI Trade Research', 'Risk Management', 'Portfolio', 'Trading Journal', 'AI Agent',
    ])
  })

  it('uses unique paths and labels', () => {
    expect(new Set(NAV_MODULES.map((m) => m.path)).size).toBe(NAV_MODULES.length)
    expect(new Set(NAV_MODULES.map((m) => m.label)).size).toBe(NAV_MODULES.length)
  })

  it('gives every module a summary so placeholders explain themselves', () => {
    for (const module of NAV_MODULES) {
      expect(module.summary.length).toBeGreaterThan(10)
    }
  })

  // Phase 5 shipped with the sidebar item marked available while App.tsx had no
  // route for it, so the link fell through to the 404 page. A module the user
  // can click has to lead somewhere.
  it('gives every available module a route in App.tsx', () => {
    const app = readFileSync(resolve(process.cwd(), 'src/App.tsx'), 'utf8')
    const declared = new Set<string>()
    const pattern = /path="([^"]+)"/g
    let match = pattern.exec(app)
    while (match !== null) {
      declared.add(match[1])
      match = pattern.exec(app)
    }
    // Routes declared through a config constant rather than a literal.
    if (app.includes('path={UNIVERSE_NAV.path}')) declared.add(UNIVERSE_NAV.path)
    if (app.includes('path={SYSTEM_NAV.path}')) declared.add(SYSTEM_NAV.path)
    // The dashboard is the index route.
    declared.add('/')

    const unrouted = NAV_MODULES.filter((m) => m.available && !declared.has(m.path)).map((m) => m.path)
    expect(unrouted).toEqual([])
  })

  it('renders a placeholder route for every module that is not available', () => {
    const app = readFileSync(resolve(process.cwd(), 'src/App.tsx'), 'utf8')
    expect(app).toContain('NAV_MODULES.filter((m) => !m.available)')
  })
})
