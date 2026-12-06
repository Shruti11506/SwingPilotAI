import { useState } from 'react'
import { LayoutGrid } from 'lucide-react'
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from '@/components/ui/card'
import { Tooltip } from '@/components/ui/tooltip'
import { cn } from '@/lib/utils'
import type { SectorInfo, SectorsInfo } from '@/types/market'

type Period = 'daily' | 'weekly' | 'monthly'

const PERIOD_LABEL: Record<Period, string> = {
  daily: '1 day',
  weekly: '1 week',
  monthly: '1 month',
}

/**
 * Diverging scale: one hue each side of a neutral midpoint, intensity by
 * magnitude. Text keeps the normal ink so identity never rests on colour alone -
 * the number is always written out.
 */
// Tailwind scans source statically, so every class must appear here as a
// literal string. Building them from a template at runtime produces nothing.
const POSITIVE_STEPS = [
  'bg-bull/10 border-bull/25',
  'bg-bull/20 border-bull/30',
  'bg-bull/30 border-bull/40',
  'bg-bull/40 border-bull/50',
]
const NEGATIVE_STEPS = [
  'bg-bear/10 border-bear/25',
  'bg-bear/20 border-bear/30',
  'bg-bear/30 border-bear/40',
  'bg-bear/40 border-bear/50',
]

function tone(value: number | null): string {
  if (value === null) return 'bg-surface-raised/50 border-dashed'
  if (Math.abs(value) < 0.15) return 'bg-surface-sunken'
  const magnitude = Math.min(Math.abs(value) / 6, 1)
  const index = magnitude < 0.25 ? 0 : magnitude < 0.5 ? 1 : magnitude < 0.75 ? 2 : 3
  return value > 0 ? POSITIVE_STEPS[index] : NEGATIVE_STEPS[index]
}

function SectorTile({ sector, period }: { sector: SectorInfo; period: Period }) {
  if (!sector.available) {
    return (
      <div className="rounded-md border border-dashed border-line bg-surface-raised/40 px-3 py-2.5">
        <div className="truncate text-xs font-medium text-content-muted">{sector.name}</div>
        <div className="mt-1 text-2xs text-content-faint">No data</div>
      </div>
    )
  }

  const ret = sector.returns[period] ?? null
  const rs = sector.relative_strength[period] ?? null

  return (
    <Tooltip
      content={
        <div className="space-y-0.5">
          <div className="font-medium">{sector.name}</div>
          <div>Return: {ret !== null ? `${ret > 0 ? '+' : ''}${ret}%` : 'unavailable'}</div>
          <div>vs benchmark: {rs !== null ? `${rs > 0 ? '+' : ''}${rs}%` : 'unavailable'}</div>
          <div>Trend: {sector.trend_label ?? 'unknown'}</div>
          {sector.rank ? <div>Rank: #{sector.rank}</div> : null}
        </div>
      }
    >
      <div
        className={cn(
          'cursor-default rounded-md border border-line px-3 py-2.5 transition-transform hover:scale-[1.02]',
          tone(rs),
        )}
      >
        <div className="flex items-start justify-between gap-1">
          <span className="truncate text-xs font-medium text-content">{sector.name}</span>
          {sector.rank ? (
            <span className="shrink-0 text-2xs text-content-faint">#{sector.rank}</span>
          ) : null}
        </div>
        <div className="tabular mt-1 text-sm font-semibold text-content">
          {ret !== null ? `${ret > 0 ? '+' : ''}${ret.toFixed(2)}%` : '—'}
        </div>
        <div className="text-2xs text-content-muted">
          {rs !== null ? `${rs > 0 ? '+' : ''}${rs.toFixed(2)}% vs index` : 'no benchmark'}
        </div>
      </div>
    </Tooltip>
  )
}

export function SectorHeatmap({ sectors }: { sectors: SectorsInfo }) {
  const [period, setPeriod] = useState<Period>('weekly')

  const groups: { label: string; names: string[]; className: string }[] = [
    { label: 'Leading', names: sectors.leading, className: 'text-bull' },
    { label: 'Improving', names: sectors.improving, className: 'text-accent-deep' },
    { label: 'Weakening', names: sectors.weakening, className: 'text-caution' },
    { label: 'Lagging', names: sectors.lagging, className: 'text-bear' },
  ]

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center gap-2">
          <LayoutGrid className="h-4 w-4 text-accent" aria-hidden />
          <CardTitle>Sector performance</CardTitle>
        </div>
        <div className="flex items-center gap-0.5 rounded-md border border-line bg-surface p-0.5">
          {(Object.keys(PERIOD_LABEL) as Period[]).map((key) => (
            <button
              key={key}
              type="button"
              onClick={() => setPeriod(key)}
              aria-pressed={period === key}
              className={cn(
                'tab-pill px-2 py-1 text-2xs',
                period === key ? 'tab-pill-active' : 'tab-pill-idle',
              )}
            >
              {PERIOD_LABEL[key]}
            </button>
          ))}
        </div>
      </CardHeader>

      <CardContent className="space-y-4">
        <div className="grid gap-2 sm:grid-cols-3 lg:grid-cols-4">
          {sectors.sectors.map((sector) => (
            <SectorTile key={sector.key} sector={sector} period={period} />
          ))}
        </div>

        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
          {groups.map((group) => (
            <div key={group.label} className="rounded-md border border-line px-3 py-2">
              <div className={cn('label-eyebrow', group.className)}>{group.label}</div>
              <div className="mt-1 text-2xs text-content-muted">
                {group.names.length ? group.names.join(', ') : '—'}
              </div>
            </div>
          ))}
        </div>
      </CardContent>

      <CardFooter>
        Ranked by relative strength against {sectors.benchmark_name ?? 'the benchmark'}, computed
        from index closes. {sectors.evidence[0] ?? ''}
      </CardFooter>
    </Card>
  )
}
