import { cn } from '@/lib/utils'

/** A labelled meter. `value`/`max` are real counts, never a decorative fill. */
export function Progress({
  value,
  max,
  label,
  className,
}: {
  value: number
  max: number
  label?: string
  className?: string
}) {
  const pct = max > 0 ? Math.min(100, Math.round((value / max) * 100)) : 0

  return (
    <div className={cn('space-y-1.5', className)}>
      {label ? (
        <div className="flex items-baseline justify-between gap-2">
          <span className="text-xs font-medium text-content-muted">{label}</span>
          <span className="tabular text-xs text-content-faint">
            {value} of {max}
          </span>
        </div>
      ) : null}
      <div
        role="progressbar"
        aria-valuenow={value}
        aria-valuemin={0}
        aria-valuemax={max}
        aria-label={label ?? 'progress'}
        className="h-2 w-full overflow-hidden rounded-full bg-surface-sunken"
      >
        <div
          className="h-full rounded-full bg-accent transition-[width] duration-700 ease-out"
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  )
}
