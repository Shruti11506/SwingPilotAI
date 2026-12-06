import { Ban, CheckCircle2, MinusCircle, ShieldAlert, TriangleAlert } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'
import type { Verdict } from '@/types/risk'

const STYLES: Record<
  Verdict,
  { label: string; icon: typeof CheckCircle2; frame: string; text: string }
> = {
  APPROVED: { label: 'Approved', icon: CheckCircle2, frame: 'border-bull/40 bg-bull/10', text: 'text-bull' },
  APPROVED_REDUCED_SIZE: {
    label: 'Approved — reduced size',
    icon: CheckCircle2,
    frame: 'border-accent/40 bg-accent-soft/60',
    text: 'text-accent-deep',
  },
  WARNING: { label: 'Approved with warnings', icon: TriangleAlert, frame: 'border-caution/40 bg-caution/10', text: 'text-caution' },
  REJECTED: { label: 'Rejected', icon: MinusCircle, frame: 'border-bear/40 bg-bear/10', text: 'text-bear' },
  BLOCKED_BY_RISK_LIMIT: { label: 'Blocked by risk limit', icon: Ban, frame: 'border-bear/50 bg-bear/15', text: 'text-bear' },
}

/**
 * The risk verdict, prominent and unambiguous.
 *
 * It sits above the Phase 6 decision on purpose: the brief gives risk final
 * authority, so a BLOCKED_BY_RISK_LIMIT is shown as the governing outcome even
 * when Phase 6 called the setup a strong candidate.
 */
export function VerdictBadge({
  verdict,
  meaning,
  explanation,
  phase6Decision,
  notice,
}: {
  verdict: Verdict
  meaning?: string
  explanation?: string
  phase6Decision?: string | null
  notice?: string
}) {
  const style = STYLES[verdict] ?? STYLES.REJECTED
  const Icon = style.icon

  return (
    <div className={cn('rounded-lg border p-4', style.frame)}>
      <div className="flex flex-wrap items-start gap-3">
        <Icon className={cn('mt-0.5 h-6 w-6 shrink-0', style.text)} aria-hidden />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className={cn('text-lg font-semibold leading-none', style.text)}>{style.label}</h2>
            {phase6Decision ? (
              <Badge variant="outline">Phase 6: {phase6Decision.replace(/_/g, ' ').toLowerCase()}</Badge>
            ) : null}
          </div>
          {meaning ? (
            <p className="mt-1.5 text-2xs leading-relaxed text-content-muted">{meaning}</p>
          ) : null}
          {explanation ? (
            <p className="mt-1.5 text-xs leading-relaxed text-content">{explanation}</p>
          ) : null}
        </div>
      </div>
      {notice ? (
        <p className="mt-3 flex gap-1.5 border-t border-line pt-2.5 text-2xs leading-relaxed text-content-faint">
          <ShieldAlert className="mt-0.5 h-3 w-3 shrink-0" aria-hidden />
          <span>{notice}</span>
        </p>
      ) : null}
    </div>
  )
}
