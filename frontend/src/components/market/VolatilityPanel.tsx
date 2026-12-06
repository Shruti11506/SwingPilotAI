import { Activity } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from '@/components/ui/card'
import { cn } from '@/lib/utils'
import type { VolatilityInfo } from '@/types/market'

const BANDS = ['low', 'normal', 'elevated', 'high', 'extreme']
const BAND_LABEL: Record<string, string> = {
  low: 'Low',
  normal: 'Normal',
  elevated: 'Elevated',
  high: 'High',
  extreme: 'Extreme',
}

export function VolatilityPanel({ volatility }: { volatility: VolatilityInfo }) {
  const unavailable = volatility.classification === 'unavailable'
  const activeIndex = BANDS.indexOf(volatility.classification)

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center gap-2">
          <Activity className="h-4 w-4 text-accent" aria-hidden />
          <CardTitle>Volatility &amp; risk</CardTitle>
        </div>
        <Badge variant={activeIndex >= 3 ? 'caution' : 'neutral'}>{volatility.label}</Badge>
      </CardHeader>

      <CardContent className="space-y-4">
        {unavailable ? (
          <p className="text-xs text-content-muted">
            {volatility.unavailable[0] ?? 'Volatility could not be measured.'}
          </p>
        ) : (
          <>
            <div className="flex gap-1">
              {BANDS.map((band, i) => (
                <div key={band} className="flex-1">
                  <div
                    className={cn(
                      'h-2 rounded-full',
                      i <= activeIndex ? 'bg-accent' : 'bg-surface-sunken',
                    )}
                  />
                  <div
                    className={cn(
                      'mt-1 text-center text-2xs',
                      i === activeIndex ? 'font-semibold text-content' : 'text-content-faint',
                    )}
                  >
                    {BAND_LABEL[band]}
                  </div>
                </div>
              ))}
            </div>

            <p className="rounded-md bg-surface-raised/60 px-3 py-2 text-xs leading-relaxed text-content-muted">
              {volatility.implication}
            </p>

            <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              {[
                { label: 'ATR', value: volatility.atr_pct !== null ? `${volatility.atr_pct}%` : null },
                { label: 'Percentile', value: volatility.percentile !== null ? `${volatility.percentile}` : null },
                {
                  label: 'Hist. vol (ann.)',
                  value: volatility.historical_vol_pct !== null ? `${volatility.historical_vol_pct.toFixed(1)}%` : null,
                },
                { label: 'India VIX', value: volatility.vix !== null ? volatility.vix.toFixed(2) : null },
              ].map((item) => (
                <div key={item.label}>
                  <dt className="label-eyebrow">{item.label}</dt>
                  <dd className="tabular mt-0.5 text-sm text-content">
                    {item.value ?? <span className="text-content-faint">—</span>}
                  </dd>
                </div>
              ))}
            </dl>
          </>
        )}

        {volatility.unavailable.length > 0 && !unavailable ? (
          <ul className="space-y-1">
            {volatility.unavailable.map((note) => (
              <li key={note} className="text-2xs text-content-faint">
                Unavailable: {note}
              </li>
            ))}
          </ul>
        ) : null}
      </CardContent>

      <CardFooter>
        Volatility measures how far price moves, not which way. High volatility is not a
        bearish signal.
      </CardFooter>
    </Card>
  )
}
