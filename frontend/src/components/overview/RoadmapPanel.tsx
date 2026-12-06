import { useState } from 'react'
import { Check, ChevronDown, Circle } from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Progress } from '@/components/ui/progress'
import { LoadingState } from '@/components/states/loading-state'
import { ErrorState } from '@/components/states/error-state'
import { cn } from '@/lib/utils'
import type { PhaseInfo } from '@/types/api'

function PhaseRow({ phase, open, onToggle }: { phase: PhaseInfo; open: boolean; onToggle: () => void }) {
  const done = phase.status === 'implemented'

  return (
    <li className="border-b border-line last:border-0">
      <button
        type="button"
        onClick={onToggle}
        aria-expanded={open}
        className="flex w-full items-center gap-3 px-4 py-2.5 text-left transition-colors hover:bg-surface-raised/60"
      >
        <span
          className={cn(
            'flex h-6 w-6 shrink-0 items-center justify-center rounded-full border text-2xs font-semibold',
            done ? 'border-bull bg-bull text-white' : 'border-line-strong text-content-faint',
          )}
        >
          {done ? <Check className="h-3 w-3" aria-hidden /> : phase.number}
        </span>
        <span className="min-w-0 flex-1">
          <span className="block truncate text-xs font-medium text-content">{phase.title}</span>
          <span className="block text-2xs text-content-faint">
            {done ? 'Built and working' : `${phase.capabilities.length} things planned`}
          </span>
        </span>
        <ChevronDown
          className={cn('h-4 w-4 shrink-0 text-content-faint transition-transform', open && 'rotate-180')}
          aria-hidden
        />
      </button>

      {open ? (
        <ul className="space-y-1.5 bg-surface-raised/40 px-4 pb-3 pt-1">
          {phase.capabilities.map((c) => (
            <li key={c} className="flex items-start gap-2 text-2xs text-content-muted">
              {done ? (
                <Check className="mt-0.5 h-3 w-3 shrink-0 text-bull" aria-hidden />
              ) : (
                <Circle className="mt-0.5 h-2.5 w-2.5 shrink-0 text-content-faint" aria-hidden />
              )}
              {c}
            </li>
          ))}
        </ul>
      ) : null}
    </li>
  )
}

/** The real build plan, expandable. Status comes from the backend, never hardcoded. */
export function RoadmapPanel({
  phases,
  loading,
  error,
  onRetry,
}: {
  phases: PhaseInfo[] | null
  loading: boolean
  error: string | null
  onRetry: () => void
}) {
  const [openPhase, setOpenPhase] = useState<number | null>(1)
  const done = phases?.filter((p) => p.status === 'implemented').length ?? 0

  return (
    <Card>
      <CardHeader>
        <CardTitle>How much is built</CardTitle>
      </CardHeader>
      <CardContent className="p-0">
        {loading && !phases ? (
          <LoadingState message="Loading the plan" />
        ) : error ? (
          <div className="p-4">
            <ErrorState
              title="Could not load the plan"
              hint="The build plan lives in the backend, so it is always accurate. Start the backend to see it."
              detail={error}
              onRetry={onRetry}
            />
          </div>
        ) : phases ? (
          <>
            <div className="border-b border-line px-4 py-3.5">
              <Progress value={done} max={phases.length} label="Steps completed" />
            </div>
            <ul>
              {phases.map((p) => (
                <PhaseRow
                  key={p.key}
                  phase={p}
                  open={openPhase === p.number}
                  onToggle={() => setOpenPhase(openPhase === p.number ? null : p.number)}
                />
              ))}
            </ul>
          </>
        ) : null}
      </CardContent>
    </Card>
  )
}
