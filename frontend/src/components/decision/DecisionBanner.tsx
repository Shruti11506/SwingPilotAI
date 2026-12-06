import { AlertOctagon, CheckCircle2, Clock, Eye, MinusCircle, ShieldAlert } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'
import type { Decision } from '@/types/decision'

const STYLES: Record<
  Decision,
  { label: string; icon: typeof CheckCircle2; frame: string; text: string }
> = {
  STRONG_CANDIDATE: {
    label: 'Strong candidate',
    icon: CheckCircle2,
    frame: 'border-bull/40 bg-bull/10',
    text: 'text-bull',
  },
  CANDIDATE: {
    label: 'Candidate',
    icon: CheckCircle2,
    frame: 'border-accent/40 bg-accent-soft/60',
    text: 'text-accent-deep',
  },
  WATCHLIST: {
    label: 'Watchlist',
    icon: Eye,
    frame: 'border-line-strong bg-surface-raised',
    text: 'text-content',
  },
  WAIT_FOR_CONFIRMATION: {
    label: 'Wait for confirmation',
    icon: Clock,
    frame: 'border-caution/40 bg-caution/10',
    text: 'text-caution',
  },
  NO_TRADE: {
    label: 'No trade',
    icon: MinusCircle,
    frame: 'border-line-strong bg-surface-sunken',
    text: 'text-content-muted',
  },
  REJECTED: {
    label: 'Rejected',
    icon: AlertOctagon,
    frame: 'border-bear/40 bg-bear/10',
    text: 'text-bear',
  },
}

/**
 * The verdict, readable in one glance.
 *
 * The decision word is the largest thing on the page on purpose: the brief's
 * requirement is that the user can understand the outcome without reading a
 * wall of text, so the reasoning sits underneath rather than in front.
 */
export function DecisionBanner({
  decision,
  definition,
  rationale,
  actionable,
  criticVerdict,
  opportunityScore,
  notice,
}: {
  decision: Decision
  definition?: string
  rationale?: string
  actionable?: boolean
  criticVerdict?: string | null
  opportunityScore?: number | null
  notice?: string
}) {
  const style = STYLES[decision] ?? STYLES.NO_TRADE
  const Icon = style.icon

  return (
    <div className={cn('rounded-lg border p-4', style.frame)}>
      <div className="flex flex-wrap items-start gap-3">
        <Icon className={cn('mt-0.5 h-6 w-6 shrink-0', style.text)} aria-hidden />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className={cn('text-lg font-semibold leading-none', style.text)}>{style.label}</h2>
            {actionable ? (
              <Badge variant="bull">actionable now</Badge>
            ) : (
              <Badge variant="outline">not actionable now</Badge>
            )}
            {criticVerdict ? (
              <Badge
                variant={
                  criticVerdict === 'PASS' ? 'bull' : criticVerdict === 'CAUTION' ? 'caution' : 'bear'
                }
              >
                critic {criticVerdict}
              </Badge>
            ) : null}
            {opportunityScore !== null && opportunityScore !== undefined ? (
              <Badge variant="neutral">opportunity {opportunityScore.toFixed(0)}/100</Badge>
            ) : (
              <Badge variant="outline">not scored</Badge>
            )}
          </div>
          {definition ? (
            <p className="mt-1.5 text-2xs leading-relaxed text-content-muted">{definition}</p>
          ) : null}
          {rationale ? (
            <p className="mt-1.5 text-xs leading-relaxed text-content">{rationale}</p>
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
