import * as React from 'react'
import { cn } from '@/lib/utils'
import { Skeleton } from './skeleton'

/**
 * A single labelled figure. `value` of null renders an em dash, never a
 * placeholder number, so an unavailable metric always looks unavailable.
 */
export function Metric({
  label,
  value,
  hint,
  loading = false,
  className,
}: {
  label: string
  value: React.ReactNode | null
  hint?: string
  loading?: boolean
  className?: string
}) {
  return (
    <div className={cn('min-w-0', className)}>
      <div className="label-eyebrow truncate">{label}</div>
      {loading ? (
        <Skeleton className="mt-1 h-4 w-16" />
      ) : (
        <div className="tabular mt-0.5 truncate text-sm text-content">
          {value === null || value === undefined ? (
            <span className="text-content-faint">—</span>
          ) : (
            value
          )}
        </div>
      )}
      {hint ? <div className="mt-0.5 truncate text-2xs text-content-faint">{hint}</div> : null}
    </div>
  )
}
