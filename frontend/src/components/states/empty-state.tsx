import * as React from 'react'
import type { LucideIcon } from 'lucide-react'
import { cn } from '@/lib/utils'

export function EmptyState({
  icon: Icon,
  title,
  description,
  footer,
  className,
}: {
  icon?: LucideIcon
  title: string
  description?: string
  footer?: React.ReactNode
  className?: string
}) {
  return (
    <div className={cn('flex flex-col items-center justify-center gap-2.5 px-6 py-10 text-center', className)}>
      {Icon ? (
        <div className="rounded-full bg-accent-soft p-3">
          <Icon className="h-5 w-5 text-accent" aria-hidden />
        </div>
      ) : null}
      <div className="text-sm font-medium text-content">{title}</div>
      {description ? (
        <p className="max-w-md text-xs leading-relaxed text-content-muted">{description}</p>
      ) : null}
      {footer}
    </div>
  )
}
