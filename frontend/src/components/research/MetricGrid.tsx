import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'
import type { Metric } from '@/types/research'

/** Crore/lakh magnitudes, which is how Indian financials are read. */
export function formatMetric(metric: Metric): string {
  if (metric.value === null) return '—'
  const v = metric.value
  switch (metric.unit) {
    case '%':
      return `${v.toFixed(1)}%`
    case 'x':
      return `${v.toFixed(2)}x`
    case 'ratio':
      return v.toFixed(2)
    case 'INR': {
      const abs = Math.abs(v)
      if (abs >= 1e7) return `₹${(v / 1e7).toFixed(abs >= 1e9 ? 0 : 1)} cr`
      if (abs >= 1e5) return `₹${(v / 1e5).toFixed(1)} L`
      return `₹${v.toFixed(2)}`
    }
    default:
      return Math.abs(v) >= 1000 ? v.toFixed(0) : v.toFixed(2)
  }
}

function toneFor(metric: Metric): string {
  if (metric.value === null || !metric.direction) return 'text-content'
  const good = metric.direction === 'higher_is_better'
  const bad = metric.direction === 'lower_is_better'
  if (!good && !bad) return 'text-content'
  // Only the sign of a growth or margin figure is safe to colour; a level like
  // debt-to-equity has no universal threshold, so it stays neutral.
  if (metric.unit !== '%') return 'text-content'
  const positive = metric.value > 0
  return positive === good ? 'text-bull' : positive === bad ? 'text-bear' : 'text-content'
}

/**
 * A metric tile grid. A metric the provider did not return shows its own
 * reason in place of the number — never a dash with no explanation, and never
 * a zero.
 */
export function MetricGrid({
  metrics,
  keys,
  columns = 4,
}: {
  metrics: Record<string, Metric>
  /** Render order. Keys absent from the bundle are skipped silently. */
  keys: string[]
  columns?: 2 | 3 | 4
}) {
  const present = keys.map((key) => metrics[key]).filter((m): m is Metric => Boolean(m))
  if (!present.length) {
    return (
      <p className="text-2xs leading-relaxed text-content-faint">
        None of these figures were returned for the selected reporting period.
      </p>
    )
  }

  return (
    <div
      className={cn(
        'grid gap-2',
        columns === 2 && 'grid-cols-1 sm:grid-cols-2',
        columns === 3 && 'grid-cols-2 lg:grid-cols-3',
        columns === 4 && 'grid-cols-2 lg:grid-cols-4',
      )}
    >
      {present.map((metric) => (
        <div key={metric.key} className="rounded-md border border-line bg-surface p-2.5">
          <div className="label-eyebrow truncate" title={metric.label}>
            {metric.label}
          </div>
          <div className={cn('tabular mt-0.5 text-sm font-medium', toneFor(metric))}>
            {formatMetric(metric)}
          </div>
          {metric.value === null && metric.reason ? (
            <p className="mt-1 text-2xs leading-relaxed text-content-faint">{metric.reason}</p>
          ) : metric.period ? (
            <div className="mt-1">
              <Badge variant="outline">{metric.period}</Badge>
            </div>
          ) : null}
        </div>
      ))}
    </div>
  )
}
