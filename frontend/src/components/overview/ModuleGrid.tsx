import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, Check, Lock, Search } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { NAV_MODULES, type NavModule } from '@/config/navigation'
import { cn } from '@/lib/utils'

function ModuleCard({ module }: { module: NavModule }) {
  const Icon = module.icon

  return (
    <Link
      to={module.path}
      className={cn(
        'card-interactive group flex flex-col rounded-lg border border-line bg-surface p-4 shadow-sm',
        module.available && 'border-accent/30 bg-accent-soft/30',
      )}
    >
      <div className="flex items-start gap-3">
        <span
          className={cn(
            'rounded-md p-2 transition-colors',
            module.available
              ? 'bg-accent text-white'
              : 'bg-surface-raised text-accent group-hover:bg-accent-soft',
          )}
        >
          <Icon className="h-4 w-4" aria-hidden />
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <h3 className="truncate text-sm font-semibold text-content">{module.label}</h3>
            {module.available ? (
              <Badge variant="bull">
                <Check className="h-2.5 w-2.5" aria-hidden />
                Ready
              </Badge>
            ) : (
              <Badge variant="outline">
                <Lock className="h-2.5 w-2.5" aria-hidden />
                Step {module.phase}
              </Badge>
            )}
          </div>
          <p className="mt-1.5 text-xs leading-relaxed text-content-muted">{module.summary}</p>
        </div>
      </div>

      <span className="mt-3 inline-flex items-center gap-1 text-2xs font-medium text-accent opacity-0 transition-opacity group-hover:opacity-100">
        {module.available ? 'Open' : 'See what this will do'}
        <ArrowRight className="h-3 w-3" aria-hidden />
      </span>
    </Link>
  )
}

/** All ten areas as cards, with a live filter so the list never feels like a wall. */
export function ModuleGrid() {
  const [query, setQuery] = useState('')
  const [only, setOnly] = useState<'all' | 'ready' | 'planned'>('all')

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase()
    return NAV_MODULES.filter((m) => {
      if (only === 'ready' && !m.available) return false
      if (only === 'planned' && m.available) return false
      if (!q) return true
      return (m.label + ' ' + m.summary).toLowerCase().includes(q)
    })
  }, [query, only])

  const filters: { key: typeof only; label: string }[] = [
    { key: 'all', label: `All ${NAV_MODULES.length}` },
    { key: 'ready', label: 'Ready now' },
    { key: 'planned', label: 'Coming later' },
  ]

  return (
    <section className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <div className="relative min-w-[12rem] flex-1">
          <Search
            className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-content-faint"
            aria-hidden
          />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search the ten areas…"
            aria-label="Search modules"
            className="h-9 w-full rounded-md border border-line bg-surface pl-8 pr-3 text-xs text-content placeholder:text-content-faint focus:border-accent/50"
          />
        </div>
        <div className="flex items-center gap-1 rounded-md border border-line bg-surface p-0.5">
          {filters.map((f) => (
            <button
              key={f.key}
              type="button"
              onClick={() => setOnly(f.key)}
              aria-pressed={only === f.key}
              className={cn(
                'tab-pill px-2.5 py-1.5 text-2xs',
                only === f.key ? 'tab-pill-active' : 'tab-pill-idle',
              )}
            >
              {f.label}
            </button>
          ))}
        </div>
      </div>

      {visible.length === 0 ? (
        <p className="rounded-lg border border-dashed border-line px-4 py-8 text-center text-xs text-content-muted">
          Nothing matches “{query}”.
        </p>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {visible.map((m) => (
            <ModuleCard key={m.path} module={m} />
          ))}
        </div>
      )}
    </section>
  )
}
