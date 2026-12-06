import { AlertTriangle, RefreshCw } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { CopyButton } from '@/components/ui/copy-button'
import { cn } from '@/lib/utils'

/**
 * Shows the real failure reason plus, where there is one, the exact fix.
 * No silent fallbacks and no invented data.
 */
export function ErrorState({
  title = 'Something went wrong',
  detail,
  hint,
  command,
  onRetry,
  className,
}: {
  title?: string
  detail?: string
  /** Plain-English next step. */
  hint?: string
  /** A command the user can copy to fix it. */
  command?: string
  onRetry?: () => void
  className?: string
}) {
  return (
    <div
      role="alert"
      className={cn('rounded-md border border-bear/30 bg-bear/5 px-4 py-3', className)}
    >
      <div className="flex items-center gap-2 text-sm font-medium text-bear">
        <AlertTriangle className="h-4 w-4" aria-hidden />
        {title}
      </div>

      {hint ? <p className="mt-1.5 text-xs text-content-muted">{hint}</p> : null}

      {command ? (
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <code className="rounded bg-surface-sunken px-2 py-1 text-2xs text-content">{command}</code>
          <CopyButton value={command} />
        </div>
      ) : null}

      {detail ? (
        <details className="mt-2 group">
          <summary className="cursor-pointer select-none text-2xs text-content-faint hover:text-content-muted">
            Technical details
          </summary>
          <p className="mt-1.5 break-words font-mono text-2xs leading-relaxed text-content-muted">
            {detail}
          </p>
        </details>
      ) : null}

      {onRetry ? (
        <Button size="sm" variant="default" onClick={onRetry} className="mt-3">
          <RefreshCw className="h-3 w-3" aria-hidden />
          Try again
        </Button>
      ) : null}
    </div>
  )
}
