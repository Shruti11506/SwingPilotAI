import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'
import type { Quality } from '@/types/research'

/** The quality score with every component, weight and signal on show. */
export function QualityBreakdown({ quality }: { quality: Quality }) {
  const bandTone =
    quality.band === 'strong' ? 'bull' : quality.band === 'adequate' ? 'accent' : quality.band === 'weak' ? 'caution' : 'bear'

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-end gap-3">
        <div>
          <div className="label-eyebrow">Quality score</div>
          <div className="tabular text-2xl font-semibold leading-none text-content">
            {quality.score === null ? (
              <span className="text-base text-content-faint">not scored</span>
            ) : (
              <>
                {quality.score.toFixed(0)}
                <span className="text-sm text-content-faint">/100</span>
              </>
            )}
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-1.5 pb-0.5">
          <Badge variant={bandTone as 'bull' | 'accent' | 'caution' | 'bear'}>{quality.band}</Badge>
          <Badge variant="outline">{Math.round(quality.coverage * 100)}% of weighting measured</Badge>
          <Badge variant={quality.confidence === 'low' ? 'caution' : 'neutral'}>
            {quality.confidence} confidence
          </Badge>
          {quality.period_label ? <Badge variant="neutral">{quality.period_label}</Badge> : null}
        </div>
      </div>

      <p className="rounded-md border border-caution/30 bg-caution/5 px-2.5 py-2 text-2xs leading-relaxed text-content-muted">
        {quality.disclaimer}
      </p>

      <div className="space-y-2">
        {quality.components.map((component) => (
          <div key={component.key} className="rounded-md border border-line bg-surface p-2.5">
            <div className="flex items-baseline justify-between gap-2">
              <span className="text-xs font-medium text-content">{component.label}</span>
              <span className="tabular text-2xs text-content-muted">
                {component.score === null ? 'not scored' : component.score.toFixed(0)}
                <span className="text-content-faint"> · weight {component.weight.toFixed(0)}</span>
              </span>
            </div>

            <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-surface-sunken">
              {component.score === null ? (
                <div className="h-full w-full bg-[repeating-linear-gradient(45deg,transparent,transparent_3px,hsl(var(--line-strong))_3px,hsl(var(--line-strong))_6px)]" />
              ) : (
                <div
                  className={cn(
                    'h-full rounded-full',
                    component.score >= 70 ? 'bg-bull' : component.score >= 45 ? 'bg-accent' : 'bg-bear',
                  )}
                  style={{ width: `${Math.max(2, Math.min(100, component.score))}%` }}
                />
              )}
            </div>

            <p className="mt-1.5 text-2xs leading-relaxed text-content-faint">{component.detail}</p>
            <ul className="mt-1.5 space-y-0.5">
              {component.signals.map((signal) => (
                <li key={signal.key} className="flex gap-1.5 text-2xs leading-relaxed">
                  <span
                    className={cn(
                      'mt-1 h-1.5 w-1.5 shrink-0 rounded-full',
                      signal.score === null
                        ? 'bg-content-faint'
                        : signal.score >= 70
                          ? 'bg-bull'
                          : signal.score <= 30
                            ? 'bg-bear'
                            : 'bg-caution',
                    )}
                    aria-hidden
                  />
                  <span className="text-content-muted">
                    <span className="text-content">{signal.label}</span>
                    {signal.score === null ? (
                      <span className="text-content-faint"> — {signal.detail}</span>
                    ) : (
                      <> — {signal.detail}</>
                    )}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>

      {quality.missing_data.length ? (
        <div>
          <div className="label-eyebrow">Not measured</div>
          <ul className="mt-1 space-y-0.5">
            {quality.missing_data.map((item) => (
              <li key={item} className="text-2xs leading-relaxed text-content-faint">· {item}</li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  )
}
