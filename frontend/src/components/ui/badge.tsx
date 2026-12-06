import * as React from 'react'
import { cva, type VariantProps } from 'class-variance-authority'
import { cn } from '@/lib/utils'

const badgeVariants = cva(
  'inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-2xs font-medium leading-none',
  {
    variants: {
      variant: {
        neutral: 'border-line bg-surface-raised text-content-muted',
        bull: 'border-bull/30 bg-bull/10 text-bull',
        bear: 'border-bear/30 bg-bear/10 text-bear',
        caution: 'border-caution/35 bg-caution/10 text-caution',
        accent: 'border-transparent bg-accent-soft text-accent-deep',
        outline: 'border-line-strong bg-transparent text-content-faint',
      },
    },
    defaultVariants: { variant: 'neutral' },
  },
)

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />
}

export { Badge, badgeVariants }
