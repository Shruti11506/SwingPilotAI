import { Check, Minus, X } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { ScoreBadge } from './ScoreBadge'
import { cn } from '@/lib/utils'
import type { CandidateInfo, MarkValue } from '@/types/scanner'

function Metric({ label, value, suffix = '', digits = 2 }: {
  label: string
  value: number | null | undefined
  suffix?: string
  digits?: number
}) {
  return (
    <div>
      <div className="label-eyebrow truncate">{label}</div>
      <div className="tabular mt-0.5 text-xs text-content">
        {value === null || value === undefined
          ? <span className="text-content-faint">unavailable</span>
          : `${value.toFixed(digits)}${suffix}`}
      </div>
    </div>
  )
}

export function CandidateDetail({
  candidate,
  profileName,
  dataAsOf,
  onMark,
  onAddToWatchlist,
  busy,
}: {
  candidate: CandidateInfo
  profileName: string
  dataAsOf: string | null
  onMark?: (mark: MarkValue) => void
  onAddToWatchlist?: () => void
  busy?: boolean
}) {
  const m = candidate.metrics
  const plain = candidate.symbol.replace('.NS', '')

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <h3 className="text-lg font-semibold text-content">{plain}</h3>
            <ScoreBadge score={candidate.score.total} disclaimer={candidate.score.disclaimer} />
          </div>
          <p className="text-xs text-content-muted">{candidate.name}</p>
          <p className="mt-0.5 text-2xs text-content-faint">
            Profile: {profileName} · data session {m.as_of ?? dataAsOf ?? 'unknown'} ·{' '}
            {m.bars_available} bars · source {m.source ?? 'unknown'}
          </p>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {onMark ? (
            <>
              <Button size="sm" variant={candidate.mark === 'interested' ? 'primary' : 'default'}
                      onClick={() => onMark('interested')} disabled={busy}>
                <Check className="h-3 w-3" aria-hidden /> Interested
              </Button>
              <Button size="sm" variant={candidate.mark === 'watch' ? 'primary' : 'default'}
                      onClick={() => onMark('watch')} disabled={busy}>
                <Minus className="h-3 w-3" aria-hidden /> Watch
              </Button>
              <Button size="sm" variant={candidate.mark === 'rejected' ? 'danger' : 'default'}
                      onClick={() => onMark('rejected')} disabled={busy}>
                <X className="h-3 w-3" aria-hidden /> Reject
              </Button>
            </>
          ) : null}
          {onAddToWatchlist ? (
            <Button size="sm" variant="soft" onClick={onAddToWatchlist} disabled={busy}>
              Add to watchlist
            </Button>
          ) : null}
        </div>
      </div>

      {/* Score breakdown */}
      <section>
        <h4 className="label-eyebrow mb-2">Score breakdown</h4>
        <ul className="space-y-1.5">
          {candidate.score.components.map((c) => (
            <li key={c.key} className="flex items-center gap-2 text-2xs">
              <span className="w-32 shrink-0 truncate text-content-muted">{c.label}</span>
              <span className="w-8 shrink-0 text-content-faint">{(c.weight * 100).toFixed(0)}%</span>
              {c.value !== null ? (
                <>
                  <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-surface-sunken">
                    <div className="h-full rounded-full bg-accent" style={{ width: `${c.value * 100}%` }} />
                  </div>
                  <span className="tabular w-12 shrink-0 text-right text-content-muted">
                    +{c.contribution?.toFixed(1)}
                  </span>
                </>
              ) : (
                <span className="flex-1 text-content-faint">no data</span>
              )}
            </li>
          ))}
        </ul>
        <p className="mt-2 text-2xs text-content-faint">
          Coverage {(candidate.score.coverage * 100).toFixed(0)}% · data-quality factor{' '}
          {candidate.score.data_quality.toFixed(2)} · {candidate.score.disclaimer}
        </p>
      </section>

      {/* Why */}
      <div className="grid gap-3 sm:grid-cols-2">
        <section className="rounded-md border border-bull/25 bg-bull/5 px-3 py-2.5">
          <h4 className="label-eyebrow mb-1.5 text-bull">Positive factors</h4>
          <ul className="space-y-1">
            {candidate.score.positives.length ? candidate.score.positives.map((p) => (
              <li key={p} className="text-2xs leading-relaxed text-content-muted">· {p}</li>
            )) : <li className="text-2xs text-content-faint">None recorded.</li>}
          </ul>
        </section>
        <section className="rounded-md border border-caution/25 bg-caution/5 px-3 py-2.5">
          <h4 className="label-eyebrow mb-1.5 text-caution">Concerns</h4>
          <ul className="space-y-1">
            {candidate.score.concerns.length ? candidate.score.concerns.map((c) => (
              <li key={c} className="text-2xs leading-relaxed text-content-muted">· {c}</li>
            )) : <li className="text-2xs text-content-faint">None recorded.</li>}
          </ul>
        </section>
      </div>

      {/* Criteria */}
      <section>
        <h4 className="label-eyebrow mb-2">Why it qualified</h4>
        <ul className="space-y-1">
          {candidate.criteria.map((c) => (
            <li key={c.key} className="flex items-start gap-2 text-2xs">
              <span className={cn(
                'mt-0.5 flex h-3.5 w-3.5 shrink-0 items-center justify-center rounded-full',
                c.passed === true ? 'bg-bull/15 text-bull'
                  : c.passed === false ? 'bg-bear/15 text-bear'
                  : 'bg-surface-sunken text-content-faint',
              )}>
                {c.passed === true ? <Check className="h-2.5 w-2.5" aria-hidden />
                  : c.passed === false ? <X className="h-2.5 w-2.5" aria-hidden />
                  : '?'}
              </span>
              <span className="text-content-muted">
                <span className="font-medium text-content">{c.label}</span>
                {c.required ? null : <Badge variant="outline" className="ml-1.5">optional</Badge>}
                {' — '}{c.detail}
              </span>
            </li>
          ))}
        </ul>
      </section>

      {/* Metrics */}
      <section>
        <h4 className="label-eyebrow mb-2">Metrics</h4>
        <div className="grid grid-cols-2 gap-x-4 gap-y-2.5 sm:grid-cols-4">
          <Metric label="Price" value={m.price} />
          <Metric label="Change" value={m.change_pct} suffix="%" />
          <Metric label="1 week" value={m.returns['1w'] ?? null} suffix="%" />
          <Metric label="1 month" value={m.returns['1m'] ?? null} suffix="%" />
          <Metric label="EMA 20" value={m.ema20} digits={1} />
          <Metric label="EMA 50" value={m.ema50} digits={1} />
          <Metric label="EMA 200" value={m.ema200} digits={1} />
          <Metric label="RSI 14" value={m.rsi14} digits={1} />
          <Metric label="ATR" value={m.atr_pct} suffix="%" />
          <Metric label="Volume x avg" value={m.relative_volume} />
          <Metric label="RS vs index (1m)" value={m.relative_strength['1m'] ?? null} suffix="%" />
          <Metric label="From 52w high" value={m.pct_from_52w_high} suffix="%" />
          <Metric label="Nearest support" value={m.nearest_support} />
          <Metric label="Nearest resistance" value={m.nearest_resistance} />
          <Metric label="Hist. volatility" value={m.hist_vol_pct} suffix="%" />
          <Metric label="Avg traded value" value={m.avg_traded_value20} digits={0} />
        </div>
        {m.missing.length ? (
          <ul className="mt-2 space-y-0.5 rounded-md bg-surface-raised/60 px-3 py-2">
            {m.missing.map((note) => (
              <li key={note} className="text-2xs text-content-faint">Unavailable: {note}</li>
            ))}
          </ul>
        ) : null}
      </section>
    </div>
  )
}
