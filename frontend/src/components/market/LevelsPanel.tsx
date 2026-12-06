import { Layers } from 'lucide-react'
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from '@/components/ui/card'
import { cn } from '@/lib/utils'
import type { LevelsInfo } from '@/types/market'

export function LevelsPanel({ levels, indexName }: { levels: LevelsInfo; indexName: string }) {
  if (levels.price === null) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>Support &amp; resistance</CardTitle>
        </CardHeader>
        <CardContent>
          <p className="text-xs text-content-muted">
            {levels.unavailable[0] ?? 'No levels could be derived.'}
          </p>
        </CardContent>
      </Card>
    )
  }

  const rows = [
    ...levels.resistance.map((z) => ({ ...z, label: 'Resistance' })).reverse(),
    { price: levels.price, label: 'Current', kind: 'price' as const },
    ...levels.support.map((z) => ({ ...z, label: 'Support' })),
  ]

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center gap-2">
          <Layers className="h-4 w-4 text-accent" aria-hidden />
          <CardTitle>Support &amp; resistance — {indexName}</CardTitle>
        </div>
      </CardHeader>

      <CardContent className="space-y-1.5">
        {rows.map((row, i) => {
          if ('kind' in row && row.kind === 'price') {
            return (
              <div
                key="price"
                className="flex items-center justify-between rounded-md border-2 border-accent/50 bg-accent-soft px-3 py-2"
              >
                <span className="text-xs font-semibold text-accent-deep">Current level</span>
                <span className="tabular text-sm font-semibold text-accent-deep">
                  {levels.price?.toLocaleString('en-IN', { maximumFractionDigits: 2 })}
                </span>
              </div>
            )
          }
          const zone = row as { lower: number; upper: number; touches: number; distance_pct: number | null; label: string }
          const isResistance = zone.label === 'Resistance'
          return (
            <div
              key={`${zone.label}-${i}`}
              className={cn(
                'flex items-center justify-between rounded-md border px-3 py-1.5',
                isResistance ? 'border-bear/25 bg-bear/5' : 'border-bull/25 bg-bull/5',
              )}
            >
              <div className="flex items-center gap-2">
                <span className={cn('text-2xs font-medium', isResistance ? 'text-bear' : 'text-bull')}>
                  {zone.label}
                </span>
                <span className="text-2xs text-content-faint">{zone.touches} touches</span>
              </div>
              <div className="text-right">
                <div className="tabular text-xs text-content">
                  {zone.lower.toLocaleString('en-IN', { maximumFractionDigits: 0 })} –{' '}
                  {zone.upper.toLocaleString('en-IN', { maximumFractionDigits: 0 })}
                </div>
                {zone.distance_pct !== null ? (
                  <div className="tabular text-2xs text-content-faint">
                    {zone.distance_pct > 0 ? '+' : ''}
                    {zone.distance_pct}% away
                  </div>
                ) : null}
              </div>
            </div>
          )
        })}
      </CardContent>

      <CardFooter>
        Zones, not exact prices: each band groups nearby swing points. Levels are
        approximate and are not guarantees.
      </CardFooter>
    </Card>
  )
}
