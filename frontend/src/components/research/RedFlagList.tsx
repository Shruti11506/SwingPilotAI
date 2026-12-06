import { AlertOctagon, AlertTriangle, Info, SearchX } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import type { RedFlags, Severity } from '@/types/research'

const ICONS: Record<Severity, typeof AlertOctagon> = {
  HIGH: AlertOctagon,
  MEDIUM: AlertTriangle,
  LOW: Info,
}

const TONE: Record<Severity, 'bear' | 'caution' | 'neutral'> = {
  HIGH: 'bear',
  MEDIUM: 'caution',
  LOW: 'neutral',
}

/**
 * Flags, and - just as prominently - the checks that could not run.
 * "No flags" on a half-retrieved statement set is the most misleading thing
 * this panel could show, so the skipped list is never collapsed away.
 */
export function RedFlagList({ redFlags }: { redFlags: RedFlags }) {
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-1.5">
        <Badge variant="bear">{redFlags.counts.HIGH ?? 0} high</Badge>
        <Badge variant="caution">{redFlags.counts.MEDIUM ?? 0} medium</Badge>
        <Badge variant="neutral">{redFlags.counts.LOW ?? 0} low</Badge>
        <Badge variant="outline">{redFlags.checks_performed.length} checks run</Badge>
        <Badge variant={redFlags.checks_skipped.length ? 'caution' : 'outline'}>
          {redFlags.checks_skipped.length} could not run
        </Badge>
      </div>

      <p className="text-2xs leading-relaxed text-content-muted">{redFlags.summary}</p>

      {redFlags.flags.length ? (
        <ul className="space-y-2">
          {redFlags.flags.map((flag) => {
            const Icon = ICONS[flag.severity]
            return (
              <li key={flag.key} className="rounded-md border border-line bg-surface p-2.5">
                <div className="flex items-start gap-2">
                  <Icon
                    className={
                      flag.severity === 'HIGH'
                        ? 'mt-0.5 h-3.5 w-3.5 shrink-0 text-bear'
                        : flag.severity === 'MEDIUM'
                          ? 'mt-0.5 h-3.5 w-3.5 shrink-0 text-caution'
                          : 'mt-0.5 h-3.5 w-3.5 shrink-0 text-content-faint'
                    }
                    aria-hidden
                  />
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="text-xs font-medium text-content">{flag.label}</span>
                      <Badge variant={TONE[flag.severity]}>{flag.severity}</Badge>
                      {flag.period ? <Badge variant="outline">{flag.period}</Badge> : null}
                      <Badge variant="outline">{flag.confidence} confidence</Badge>
                    </div>
                    <p className="mt-1 text-2xs leading-relaxed text-content-muted">{flag.explanation}</p>
                    {Object.keys(flag.metrics).length ? (
                      <div className="mt-1.5 flex flex-wrap gap-x-3 gap-y-0.5">
                        {Object.entries(flag.metrics).map(([key, value]) => (
                          <span key={key} className="tabular text-2xs text-content-faint">
                            {key}: {value === null ? '—' : formatMetric(value)}
                          </span>
                        ))}
                      </div>
                    ) : null}
                    {flag.data_limitations ? (
                      <p className="mt-1 text-2xs leading-relaxed text-content-faint">
                        Limitation: {flag.data_limitations}
                      </p>
                    ) : null}
                  </div>
                </div>
              </li>
            )
          })}
        </ul>
      ) : (
        <div className="rounded-md border border-line bg-surface-raised/40 p-3">
          <p className="text-2xs leading-relaxed text-content-muted">
            No flag was raised by the checks that could run. That is not the same as a clean
            company — read the list below.
          </p>
        </div>
      )}

      {redFlags.checks_skipped.length ? (
        <div className="rounded-md border border-caution/30 bg-caution/5 p-2.5">
          <div className="flex items-center gap-1.5">
            <SearchX className="h-3.5 w-3.5 text-caution" aria-hidden />
            <span className="label-eyebrow text-caution">Checks that could not run</span>
          </div>
          <ul className="mt-1.5 space-y-1">
            {redFlags.checks_skipped.map((check) => (
              <li key={check.key} className="text-2xs leading-relaxed text-content-muted">
                <span className="text-content">{check.label}</span> — {check.reason}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  )
}

function formatMetric(value: number): string {
  const abs = Math.abs(value)
  if (abs >= 1e7) return `${(value / 1e7).toFixed(2)}cr`
  if (abs >= 1e5) return `${(value / 1e5).toFixed(2)}L`
  return value.toFixed(2)
}
