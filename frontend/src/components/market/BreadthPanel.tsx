import { Users } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from '@/components/ui/card'
import { cn } from '@/lib/utils'
import type { BreadthInfo } from '@/types/market'

const PARTICIPATION: Record<string, 'bull' | 'bear' | 'caution' | 'neutral'> = {
  strong: 'bull',
  healthy: 'bull',
  weak: 'caution',
  deteriorating: 'bear',
  unavailable: 'neutral',
}

function Meter({ label, value }: { label: string; value: number | null }) {
  if (value === null) {
    return (
      <div>
        <div className="flex justify-between text-2xs">
          <span className="text-content-muted">{label}</span>
          <span className="text-content-faint">unavailable</span>
        </div>
        <div className="mt-1 h-2 w-full rounded-full border border-dashed border-line" />
      </div>
    )
  }
  return (
    <div>
      <div className="flex justify-between text-2xs">
        <span className="text-content-muted">{label}</span>
        <span className="tabular font-medium text-content">{value.toFixed(1)}%</span>
      </div>
      <div className="mt-1 h-2 w-full overflow-hidden rounded-full bg-surface-sunken">
        <div
          className={cn('h-full rounded-full', value >= 55 ? 'bg-bull' : value >= 40 ? 'bg-caution' : 'bg-bear')}
          style={{ width: `${Math.max(0, Math.min(100, value))}%` }}
        />
      </div>
    </div>
  )
}

export function BreadthPanel({ breadth }: { breadth: BreadthInfo }) {
  const total = (breadth.advancing ?? 0) + (breadth.declining ?? 0) + (breadth.unchanged ?? 0)
  const advPct = total ? ((breadth.advancing ?? 0) / total) * 100 : 0
  const decPct = total ? ((breadth.declining ?? 0) / total) * 100 : 0

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center gap-2">
          <Users className="h-4 w-4 text-accent" aria-hidden />
          <CardTitle>Market breadth</CardTitle>
        </div>
        <Badge variant={PARTICIPATION[breadth.participation] ?? 'neutral'}>
          {breadth.participation_label}
        </Badge>
      </CardHeader>

      <CardContent className="space-y-4">
        {breadth.participation === 'unavailable' ? (
          <p className="text-xs text-content-muted">
            Breadth could not be calculated. {breadth.unavailable[0] ?? ''}
          </p>
        ) : (
          <>
            <div>
              <div className="mb-1 flex justify-between text-2xs text-content-muted">
                <span className="text-bull">{breadth.advancing} advancing</span>
                <span className="text-bear">{breadth.declining} declining</span>
              </div>
              <div className="flex h-3 w-full overflow-hidden rounded-full bg-surface-sunken">
                <div className="h-full bg-bull" style={{ width: `${advPct}%` }} />
                <div className="h-full bg-surface-sunken" style={{ width: `${100 - advPct - decPct}%` }} />
                <div className="h-full bg-bear" style={{ width: `${decPct}%` }} />
              </div>
              {breadth.advance_decline_ratio !== null ? (
                <p className="mt-1 text-2xs text-content-faint">
                  Advance/decline ratio{' '}
                  <span className="tabular text-content-muted">{breadth.advance_decline_ratio}</span>
                </p>
              ) : null}
            </div>

            <div className="space-y-2.5">
              <div className="label-eyebrow">Stocks above their moving average</div>
              <Meter label="Above EMA 20" value={breadth.pct_above_ema.ema20 ?? null} />
              <Meter label="Above EMA 50" value={breadth.pct_above_ema.ema50 ?? null} />
              <Meter label="Above EMA 200" value={breadth.pct_above_ema.ema200 ?? null} />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div className="rounded-md border border-line px-3 py-2">
                <div className="label-eyebrow">New 52-week highs</div>
                <div className="tabular mt-0.5 text-sm text-bull">
                  {breadth.new_52w_highs ?? '—'}
                </div>
              </div>
              <div className="rounded-md border border-line px-3 py-2">
                <div className="label-eyebrow">New 52-week lows</div>
                <div className="tabular mt-0.5 text-sm text-bear">
                  {breadth.new_52w_lows ?? '—'}
                </div>
              </div>
            </div>
          </>
        )}

        {breadth.unavailable.length > 0 && breadth.participation !== 'unavailable' ? (
          <ul className="space-y-1 rounded-md bg-surface-raised/60 px-3 py-2">
            {breadth.unavailable.map((note) => (
              <li key={note} className="text-2xs text-content-faint">
                Unavailable: {note}
              </li>
            ))}
          </ul>
        ) : null}
      </CardContent>

      <CardFooter>
        Computed from {breadth.symbols_with_data} of {breadth.universe_size}{' '}
        {breadth.universe_name ?? 'universe'} members
        {breadth.universe_is_fallback
          ? ` · constituent list is a checked-in snapshot from ${breadth.universe_as_of ?? 'an earlier date'}`
          : ''}
        . No exchange breadth feed is used; these are calculated from price data.
      </CardFooter>
    </Card>
  )
}
