import { Loader2 } from 'lucide-react'
import { cn } from '@/lib/utils'

export function LoadingState({
  message = 'Loading',
  className,
}: {
  message?: string
  className?: string
}) {
  return (
    <div
      role="status"
      aria-live="polite"
      className={cn('flex items-center justify-center gap-2 px-4 py-10 text-sm text-content-muted', className)}
    >
      <Loader2 className="h-4 w-4 animate-spin text-accent" aria-hidden />
      <span>{message}…</span>
    </div>
  )
}
