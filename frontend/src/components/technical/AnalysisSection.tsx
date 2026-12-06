import { useState, type ReactNode } from 'react'
import { ChevronDown } from 'lucide-react'
import { cn } from '@/lib/utils'

/** An expandable analysis block with evidence and conflicting evidence. */
export function AnalysisSection({
  title,
  verdict,
  verdictTone = 'neutral',
  evidence = [],
  conflicts = [],
  unavailable = [],
  children,
  defaultOpen = false,
}: {
  title: string
  verdict?: string | null
  verdictTone?: 'bull' | 'bear' | 'caution' | 'neutral'
  evidence?: string[]
  conflicts?: string[]
  unavailable?: string[]
  children?: ReactNode
  defaultOpen?: boolean
}) {
  const [open, setOpen] = useState(defaultOpen)
  const tone = {
    bull: 'text-bull',
    bear: 'text-bear',
    caution: 'text-caution',
    neutral: 'text-content',
  }[verdictTone]

  return (
    <div className="border-b border-line last:border-0">
      <button
        type="button"
        onClick={() => setOpen(!open)}
        aria-expanded={open}
        className="flex w-full items-center gap-3 px-4 py-2.5 text-left transition-colors hover:bg-surface-raised/50"
      >
        <span className="min-w-0 flex-1">
          <span className="block text-xs font-medium text-content">{title}</span>
          {verdict ? <span className={cn('block text-2xs', tone)}>{verdict}</span> : null}
        </span>
        <ChevronDown
          className={cn('h-4 w-4 shrink-0 text-content-faint transition-transform', open && 'rotate-180')}
          aria-hidden
        />
      </button>

      {open ? (
        <div className="space-y-2.5 bg-surface-raised/40 px-4 pb-3.5 pt-1">
          {children}
          {evidence.length ? (
            <div>
              <div className="label-eyebrow text-bull">Supporting</div>
              <ul className="mt-1 space-y-0.5">
                {evidence.map((e) => (
                  <li key={e} className="text-2xs leading-relaxed text-content-muted">· {e}</li>
                ))}
              </ul>
            </div>
          ) : null}
          {conflicts.length ? (
            <div>
              <div className="label-eyebrow text-caution">Conflicting</div>
              <ul className="mt-1 space-y-0.5">
                {conflicts.map((c) => (
                  <li key={c} className="text-2xs leading-relaxed text-content-muted">· {c}</li>
                ))}
              </ul>
            </div>
          ) : null}
          {unavailable.length ? (
            <div>
              <div className="label-eyebrow">Could not be calculated</div>
              <ul className="mt-1 space-y-0.5">
                {unavailable.map((u) => (
                  <li key={u} className="text-2xs leading-relaxed text-content-faint">· {u}</li>
                ))}
              </ul>
            </div>
          ) : null}
        </div>
      ) : null}
    </div>
  )
}
