import { cn } from '@/lib/utils'

export type StatusTone = 'ok' | 'warn' | 'error' | 'idle'

const TONE_CLASS: Record<StatusTone, string> = {
  ok: 'bg-bull',
  warn: 'bg-caution',
  error: 'bg-bear',
  idle: 'bg-content-faint',
}

export function StatusDot({
  tone,
  className,
  label,
  pulse = false,
}: {
  tone: StatusTone
  className?: string
  label?: string
  pulse?: boolean
}) {
  return (
    <span className={cn('relative inline-flex h-2 w-2 shrink-0', className)}>
      {pulse ? (
        <span
          className={cn('absolute inline-flex h-full w-full animate-ping rounded-full opacity-60', TONE_CLASS[tone])}
          aria-hidden
        />
      ) : null}
      <span
        role={label ? 'img' : undefined}
        aria-label={label}
        className={cn('relative inline-flex h-2 w-2 rounded-full', TONE_CLASS[tone])}
      />
    </span>
  )
}
