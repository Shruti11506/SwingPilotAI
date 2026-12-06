import { Tooltip } from '@/components/ui/tooltip'
import { cn } from '@/lib/utils'

/** The screening score. Never described as a probability. */
export function ScoreBadge({
  score,
  disclaimer,
  size = 'md',
}: {
  score: number | null
  disclaimer?: string
  size?: 'sm' | 'md'
}) {
  if (score === null) {
    return <span className="text-2xs text-content-faint">not scored</span>
  }
  const tone =
    score >= 75 ? 'bg-bull/15 text-bull border-bull/30'
    : score >= 55 ? 'bg-accent-soft text-accent-deep border-accent/30'
    : score >= 40 ? 'bg-caution/10 text-caution border-caution/30'
    : 'bg-bear/10 text-bear border-bear/30'

  return (
    <Tooltip content={disclaimer ?? 'A screening score, not a probability of profit.'}>
      <span
        className={cn(
          'tabular inline-flex cursor-default items-center rounded-md border font-semibold',
          tone,
          size === 'sm' ? 'px-1.5 py-0.5 text-2xs' : 'px-2 py-1 text-sm',
        )}
      >
        {score.toFixed(0)}
      </span>
    </Tooltip>
  )
}
