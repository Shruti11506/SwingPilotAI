import { ArrowLeftRight, CheckCircle2, CircleAlert, TriangleAlert } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'
import type { Alignment, CombinedIntelligence } from '@/types/research'

const KIND_ICON = {
  agreement: CheckCircle2,
  conflict: ArrowLeftRight,
  caution: TriangleAlert,
} as const

const KIND_TONE = {
  agreement: 'text-bull',
  conflict: 'text-caution',
  caution: 'text-bear',
} as const

function pct(value: number | null, digits = 1): string {
  return value === null ? '—' : `${value.toFixed(digits)}%`
}

function num(value: number | null, digits = 2): string {
  return value === null ? '—' : value.toFixed(digits)
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-baseline justify-between gap-2 border-b border-line py-1 last:border-0">
      <span className="text-2xs text-content-muted">{label}</span>
      <span className="tabular text-2xs text-content">{value}</span>
    </div>
  )
}

/**
 * Technical, fundamental and news side by side, with the places they agree
 * and the places they contradict each other.
 *
 * It deliberately stops short of a verdict. Turning three views into one
 * BUY/SELL call is Phase 6's job, and doing it here would be a recommendation
 * with none of the risk machinery behind it.
 */
export function CombinedPanel({ combined }: { combined: CombinedIntelligence }) {
  const { technical, fundamental, news } = combined

  return (
    <div className="space-y-3">
      <p className="rounded-md border border-accent/25 bg-accent-soft/40 px-2.5 py-2 text-2xs leading-relaxed text-content-muted">
        {combined.notice}
      </p>

      <p className="text-2xs leading-relaxed text-content-muted">{combined.narrative}</p>

      <div className="grid gap-2 lg:grid-cols-3">
        <div className="rounded-md border border-line bg-surface p-2.5">
          <div className="label-eyebrow">Technical</div>
          {technical.unavailable_reason ? (
            <p className="mt-1 text-2xs leading-relaxed text-content-faint">
              {technical.unavailable_reason}
            </p>
          ) : (
            <div className="mt-1">
              <Row label="Trend" value={technical.trend ?? '—'} />
              <Row label="Momentum" value={technical.momentum ?? '—'} />
              <Row label="Volume" value={technical.volume ?? '—'} />
              <Row label="Structure" value={technical.structure ?? '—'} />
              <Row label="Volatility" value={technical.volatility ?? '—'} />
              <Row
                label="Score"
                value={
                  technical.score === null
                    ? '—'
                    : `${technical.score.toFixed(0)}/100${technical.score_band ? ` · ${technical.score_band}` : ''}`
                }
              />
              <Row label="Setup" value={technical.setup_conclusion ?? '—'} />
              {technical.as_of ? <Row label="As of" value={technical.as_of} /> : null}
            </div>
          )}
          {technical.cannot_calculate.length ? (
            <p className="mt-1.5 text-2xs leading-relaxed text-content-faint">
              Not calculated: {technical.cannot_calculate.join(', ')}
            </p>
          ) : null}
        </div>

        <div className="rounded-md border border-line bg-surface p-2.5">
          <div className="label-eyebrow">Fundamental</div>
          {fundamental.unavailable_reason ? (
            <p className="mt-1 text-2xs leading-relaxed text-content-faint">
              {fundamental.unavailable_reason}
            </p>
          ) : (
            <div className="mt-1">
              <Row
                label="Quality"
                value={
                  fundamental.quality_score === null
                    ? '—'
                    : `${fundamental.quality_score.toFixed(0)}/100${fundamental.quality_band ? ` · ${fundamental.quality_band}` : ''}`
                }
              />
              <Row label="Revenue growth" value={pct(fundamental.revenue_growth)} />
              <Row label="Profit growth" value={pct(fundamental.profit_growth)} />
              <Row label="Operating margin" value={pct(fundamental.operating_margin)} />
              <Row label="Net margin" value={pct(fundamental.net_margin)} />
              <Row label="ROE" value={pct(fundamental.roe)} />
              <Row label="ROCE" value={pct(fundamental.roce)} />
              <Row label="Debt / equity" value={num(fundamental.debt_to_equity)} />
              <Row label="Cash conversion" value={pct(fundamental.cash_conversion)} />
              {fundamental.period_label ? <Row label="Period" value={fundamental.period_label} /> : null}
            </div>
          )}
          {fundamental.high_severity_flags.length ? (
            <p className="mt-1.5 text-2xs leading-relaxed text-bear">
              High-severity flags: {fundamental.high_severity_flags.join(', ')}
            </p>
          ) : null}
          {fundamental.missing.length ? (
            <p className="mt-1 text-2xs leading-relaxed text-content-faint">
              Missing: {fundamental.missing.join(', ')}
            </p>
          ) : null}
        </div>

        <div className="rounded-md border border-line bg-surface p-2.5">
          <div className="label-eyebrow">News</div>
          {news.unavailable_reason ? (
            <p className="mt-1 text-2xs leading-relaxed text-content-faint">{news.unavailable_reason}</p>
          ) : (
            <div className="mt-1">
              <Row label="Events" value={String(news.event_count)} />
              <Row label="Articles" value={String(news.article_count)} />
              <Row
                label="High impact"
                value={news.high_impact.length ? String(news.high_impact.length) : 'none'}
              />
              <Row
                label="Event risk"
                value={
                  news.event_risk_within_days === null
                    ? 'none dated'
                    : `within ${news.event_risk_within_days}d`
                }
              />
            </div>
          )}
          {news.positive_catalysts.length ? (
            <div className="mt-1.5">
              <div className="label-eyebrow text-bull">Positive catalysts</div>
              <ul className="mt-0.5 space-y-0.5">
                {news.positive_catalysts.map((item) => (
                  <li key={item} className="text-2xs leading-relaxed text-content-muted">· {item}</li>
                ))}
              </ul>
            </div>
          ) : null}
          {news.negative_catalysts.length ? (
            <div className="mt-1.5">
              <div className="label-eyebrow text-bear">Negative catalysts</div>
              <ul className="mt-0.5 space-y-0.5">
                {news.negative_catalysts.map((item) => (
                  <li key={item} className="text-2xs leading-relaxed text-content-muted">· {item}</li>
                ))}
              </ul>
            </div>
          ) : null}
          {news.note ? (
            <p className="mt-1.5 text-2xs leading-relaxed text-content-faint">{news.note}</p>
          ) : null}
        </div>
      </div>

      {combined.alignments.length ? (
        <div>
          <div className="label-eyebrow">Where the views agree and disagree</div>
          <ul className="mt-1 space-y-1.5">
            {combined.alignments.map((alignment: Alignment) => {
              const Icon = KIND_ICON[alignment.kind]
              return (
                <li key={alignment.key} className="rounded-md border border-line bg-surface p-2.5">
                  <div className="flex items-start gap-2">
                    <Icon className={cn('mt-0.5 h-3.5 w-3.5 shrink-0', KIND_TONE[alignment.kind])} aria-hidden />
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="text-xs font-medium text-content">{alignment.headline}</span>
                        <Badge
                          variant={
                            alignment.kind === 'agreement'
                              ? 'bull'
                              : alignment.kind === 'conflict'
                                ? 'caution'
                                : 'bear'
                          }
                        >
                          {alignment.kind}
                        </Badge>
                        {alignment.views.map((view) => (
                          <Badge key={view} variant="outline">{view}</Badge>
                        ))}
                      </div>
                      <p className="mt-0.5 text-2xs leading-relaxed text-content-muted">{alignment.detail}</p>
                    </div>
                  </div>
                </li>
              )
            })}
          </ul>
        </div>
      ) : null}

      {combined.data_gaps.length ? (
        <div className="rounded-md border border-caution/30 bg-caution/5 p-2.5">
          <div className="flex items-center gap-1.5">
            <CircleAlert className="h-3.5 w-3.5 text-caution" aria-hidden />
            <span className="label-eyebrow text-caution">Data gaps behind this view</span>
          </div>
          <ul className="mt-1 space-y-0.5">
            {combined.data_gaps.map((gap) => (
              <li key={gap} className="text-2xs leading-relaxed text-content-muted">· {gap}</li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  )
}
