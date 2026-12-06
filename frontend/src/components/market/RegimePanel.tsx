import { AlertTriangle, Gauge, Info } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Tooltip } from '@/components/ui/tooltip'
import { cn } from '@/lib/utils'
import type { RegimeInfo } from '@/types/market'

const POSTURE_STYLE: Record<string, string> = {
  aggressive: 'border-bull/40 bg-bull/10 text-bull',
  selective: 'border-accent/40 bg-accent-soft text-accent-deep',
  defensive: 'border-caution/40 bg-caution/10 text-caution',
  no_edge: 'border-line-strong bg-surface-raised text-content-muted',
}

/** Score bar from -1 to +1 with a neutral midpoint. */
function ScoreBar({ score }: { score: number }) {
  const pct = ((score + 1) / 2) * 100
  return (
    <div className="relative h-2 w-full overflow-hidden rounded-full bg-gradient-to-r from-bear/25 via-surface-sunken to-bull/25">
      <div className="absolute left-1/2 top-0 h-full w-px bg-line-strong" />
      <div
        className={cn(
          'absolute top-1/2 h-3 w-3 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-surface',
          score > 0.1 ? 'bg-bull' : score < -0.1 ? 'bg-bear' : 'bg-content-faint',
        )}
        style={{ left: `${pct}%` }}
      />
    </div>
  )
}

export function RegimePanel({ regime }: { regime: RegimeInfo }) {
  const unavailable = regime.classification === 'unavailable'

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center gap-2">
          <Gauge className="h-4 w-4 text-accent" aria-hidden />
          <CardTitle>Market regime</CardTitle>
        </div>
        <Tooltip
          content={`Confidence is the share of inputs that had data: ${(regime.confidence * 100).toFixed(0)}%.`}
        >
          <span className="cursor-default">
            <Badge variant={regime.confidence >= 0.75 ? 'neutral' : 'caution'}>
              {(regime.confidence * 100).toFixed(0)}% confidence
            </Badge>
          </span>
        </Tooltip>
      </CardHeader>

      <CardContent className="space-y-4">
        <div>
          <div className="flex flex-wrap items-baseline gap-2">
            <h3 className="text-xl font-semibold tracking-tight text-content">{regime.label}</h3>
            {regime.volatility_override ? (
              <Badge variant="caution">
                <AlertTriangle className="h-2.5 w-2.5" aria-hidden />
                Volatility override
              </Badge>
            ) : null}
          </div>

          {regime.score !== null ? (
            <div className="mt-3 space-y-1.5">
              <ScoreBar score={regime.score} />
              <div className="flex justify-between text-2xs text-content-faint">
                <span>bearish −1</span>
                <span className="tabular font-medium text-content-muted">
                  score {regime.score >= 0 ? '+' : ''}
                  {regime.score.toFixed(2)}
                </span>
                <span>+1 bullish</span>
              </div>
            </div>
          ) : (
            <p className="mt-2 text-xs text-content-muted">
              No score: not enough data to classify the market.
            </p>
          )}
        </div>

        <div className={cn('rounded-md border px-3 py-2.5', POSTURE_STYLE[regime.posture] ?? POSTURE_STYLE.no_edge)}>
          <div className="text-sm font-semibold">{regime.posture_label}</div>
          <p className="mt-0.5 text-xs opacity-90">{regime.posture_detail}</p>
          <p className="mt-1.5 text-2xs opacity-75">
            A stance, not a buy or sell signal.
          </p>
        </div>

        {!unavailable ? (
          <div>
            <div className="label-eyebrow mb-2">What produced this</div>
            <ul className="space-y-1.5">
              {regime.components.map((c) => (
                <li key={c.key} className="flex items-center gap-2 text-xs">
                  <span className="w-36 shrink-0 truncate text-content-muted">{c.label}</span>
                  <span className="w-10 shrink-0 text-2xs text-content-faint">
                    {(c.weight * 100).toFixed(0)}%
                  </span>
                  {c.available && c.score !== null ? (
                    <>
                      <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-surface-sunken">
                        <div
                          className={cn('h-full rounded-full', c.score >= 0 ? 'bg-bull' : 'bg-bear')}
                          style={{ width: `${Math.abs(c.score) * 100}%`, marginLeft: c.score >= 0 ? '50%' : `${50 - Math.abs(c.score) * 50}%` }}
                        />
                      </div>
                      <span className="tabular w-12 shrink-0 text-right text-2xs text-content-muted">
                        {c.score >= 0 ? '+' : ''}
                        {c.score.toFixed(2)}
                      </span>
                    </>
                  ) : (
                    <span className="flex-1 text-2xs text-content-faint">No data</span>
                  )}
                </li>
              ))}
            </ul>
          </div>
        ) : null}

        <details className="group">
          <summary className="flex cursor-pointer select-none items-center gap-1.5 text-2xs text-content-faint hover:text-content-muted">
            <Info className="h-3 w-3" aria-hidden />
            How this is calculated, and what it cannot tell you
          </summary>
          <div className="mt-2 space-y-2 rounded-md bg-surface-raised/60 px-3 py-2.5">
            <ul className="space-y-1">
              {regime.evidence.map((line) => (
                <li key={line} className="text-2xs leading-relaxed text-content-muted">
                  · {line}
                </li>
              ))}
            </ul>
            <div>
              <div className="label-eyebrow mb-1">Limitations</div>
              <ul className="space-y-1">
                {regime.limitations.map((line) => (
                  <li key={line} className="text-2xs leading-relaxed text-content-faint">
                    · {line}
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </details>
      </CardContent>
    </Card>
  )
}
