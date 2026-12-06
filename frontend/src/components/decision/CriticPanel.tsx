import { AlertOctagon, AlertTriangle, Info, SearchX, Swords } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import type { Critic } from '@/types/decision'

const ICONS: Record<string, typeof AlertOctagon> = {
  critical: AlertOctagon,
  high: AlertTriangle,
  medium: AlertTriangle,
  low: Info,
}

const TONES: Record<string, 'bear' | 'caution' | 'neutral'> = {
  critical: 'bear',
  high: 'bear',
  medium: 'caution',
  low: 'neutral',
}

/**
 * The case against the trade, with the checks that could not run shown beside
 * it - a clean critic report on half the evidence is not a clean report.
 */
export function CriticPanel({ critic }: { critic: Critic }) {
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-1.5">
        <Badge
          variant={
            critic.verdict === 'PASS' ? 'bull' : critic.verdict === 'CAUTION' ? 'caution' : 'bear'
          }
        >
          {critic.verdict}
        </Badge>
        <Badge variant="outline">{critic.checks_performed.length} checks run</Badge>
        <Badge variant={critic.checks_skipped.length ? 'caution' : 'outline'}>
          {critic.checks_skipped.length} could not run
        </Badge>
        <Badge variant="outline">{critic.concerns.length} concern(s)</Badge>
      </div>

      <div className="rounded-md border border-line bg-surface p-2.5">
        <div className="flex items-center gap-1.5">
          <Swords className="h-3.5 w-3.5 text-content-muted" aria-hidden />
          <span className="label-eyebrow">Counter-thesis</span>
        </div>
        <p className="mt-1 text-xs leading-relaxed text-content">{critic.counter_thesis}</p>
      </div>

      {critic.concerns.length ? (
        <ul className="space-y-2">
          {critic.concerns.map((concern) => {
            const Icon = ICONS[concern.severity] ?? Info
            return (
              <li key={concern.key} className="rounded-md border border-line bg-surface p-2.5">
                <div className="flex items-start gap-2">
                  <Icon
                    className={
                      concern.severity === 'critical' || concern.severity === 'high'
                        ? 'mt-0.5 h-3.5 w-3.5 shrink-0 text-bear'
                        : concern.severity === 'medium'
                          ? 'mt-0.5 h-3.5 w-3.5 shrink-0 text-caution'
                          : 'mt-0.5 h-3.5 w-3.5 shrink-0 text-content-faint'
                    }
                    aria-hidden
                  />
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="text-xs font-medium text-content">{concern.headline}</span>
                      <Badge variant={TONES[concern.severity] ?? 'neutral'}>
                        {concern.severity}
                      </Badge>
                    </div>
                    <p className="mt-1 text-2xs leading-relaxed text-content-muted">
                      {concern.evidence}
                    </p>
                    <p className="mt-1 text-2xs leading-relaxed text-content-faint">
                      How it fails: {concern.failure_scenario}
                    </p>
                  </div>
                </div>
              </li>
            )
          })}
        </ul>
      ) : (
        <p className="text-2xs leading-relaxed text-content-muted">
          No concern was raised by the checks that could run.
        </p>
      )}

      {critic.checks_skipped.length ? (
        <div className="rounded-md border border-caution/30 bg-caution/5 p-2.5">
          <div className="flex items-center gap-1.5">
            <SearchX className="h-3.5 w-3.5 text-caution" aria-hidden />
            <span className="label-eyebrow text-caution">Checks that could not run</span>
          </div>
          <ul className="mt-1.5 space-y-0.5">
            {critic.checks_skipped.map((check) => (
              <li key={check} className="text-2xs leading-relaxed text-content-muted">· {check}</li>
            ))}
          </ul>
        </div>
      ) : null}

      {critic.invalidation_conditions.length ? (
        <div>
          <div className="label-eyebrow">Conditions that invalidate the setup</div>
          <ul className="mt-1 space-y-0.5">
            {critic.invalidation_conditions.map((item) => (
              <li key={item} className="text-2xs leading-relaxed text-content-muted">· {item}</li>
            ))}
          </ul>
        </div>
      ) : null}

      <p className="text-2xs leading-relaxed text-content-faint">{critic.better_alternative_note}</p>
    </div>
  )
}
