import { ArrowLeftRight, Ban, CheckCircle2 } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'
import type { Fusion, Signal } from '@/types/decision'

function toneFor(direction: number): string {
  if (direction >= 0.2) return 'text-bull'
  if (direction <= -0.2) return 'text-bear'
  return 'text-content-muted'
}

/** A direction bar centred on zero, so bullish and bearish are visibly opposite. */
function DirectionBar({ signal }: { signal: Signal }) {
  const magnitude = Math.min(1, Math.abs(signal.direction)) * 50
  const positive = signal.direction >= 0
  return (
    <div className="relative mt-1.5 h-1.5 overflow-hidden rounded-full bg-surface-sunken">
      <div className="absolute left-1/2 top-0 h-full w-px bg-line-strong" aria-hidden />
      {signal.available ? (
        <div
          className={cn('absolute top-0 h-full rounded-full', positive ? 'bg-bull' : 'bg-bear')}
          style={
            positive
              ? { left: '50%', width: `${magnitude}%` }
              : { right: '50%', width: `${magnitude}%` }
          }
        />
      ) : (
        <div className="h-full w-full bg-[repeating-linear-gradient(45deg,transparent,transparent_3px,hsl(var(--line-strong))_3px,hsl(var(--line-strong))_6px)]" />
      )}
    </div>
  )
}

/**
 * The ten signals, plus the places they agree and disagree.
 *
 * A signal that could not be read is drawn hatched rather than centred, so
 * "unknown" never looks like "neutral".
 */
export function SignalGrid({ fusion }: { fusion: Fusion }) {
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-1.5">
        {fusion.score === null ? (
          <Badge variant="outline">no weight of evidence</Badge>
        ) : (
          <Badge
            variant={fusion.score >= 18 ? 'bull' : fusion.score <= -18 ? 'bear' : 'neutral'}
          >
            {fusion.score > 0 ? '+' : ''}
            {fusion.score.toFixed(1)} · {fusion.label}
          </Badge>
        )}
        <Badge variant="outline">{Math.round(fusion.coverage * 100)}% of weighting read</Badge>
        {fusion.conflicts.length ? (
          <Badge variant="caution">{fusion.conflicts.length} conflict(s)</Badge>
        ) : null}
        {fusion.vetoes.length ? <Badge variant="bear">{fusion.vetoes.length} veto(es)</Badge> : null}
      </div>

      <div className="grid gap-2 sm:grid-cols-2">
        {fusion.signals.map((signal) => (
          <div key={signal.key} className="rounded-md border border-line bg-surface p-2.5">
            <div className="flex items-baseline justify-between gap-2">
              <span className="text-xs font-medium text-content">{signal.label}</span>
              {signal.available ? (
                <span className={cn('tabular text-2xs', toneFor(signal.direction))}>
                  {signal.direction > 0 ? '+' : ''}
                  {signal.direction.toFixed(2)}
                </span>
              ) : (
                <span className="text-2xs text-content-faint">not measured</span>
              )}
            </div>
            <DirectionBar signal={signal} />
            <p className="mt-1.5 text-2xs leading-relaxed text-content-muted">
              {signal.available ? signal.detail : signal.unavailable_reason}
            </p>
            {signal.available ? (
              <div className="mt-1 flex flex-wrap gap-x-2.5 text-2xs text-content-faint">
                <span>strength {signal.strength.toFixed(2)}</span>
                <span>confidence {signal.confidence.toFixed(2)}</span>
                {signal.stale ? <span className="text-caution">stale</span> : null}
              </div>
            ) : null}
          </div>
        ))}
      </div>

      {fusion.agreements.length ? (
        <div>
          <div className="label-eyebrow text-bull">Where the signals agree</div>
          <ul className="mt-1 space-y-0.5">
            {fusion.agreements.map((item) => (
              <li key={item} className="flex gap-1.5 text-2xs leading-relaxed text-content-muted">
                <CheckCircle2 className="mt-0.5 h-3 w-3 shrink-0 text-bull" aria-hidden />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {fusion.conflicts.length ? (
        <div>
          <div className="label-eyebrow text-caution">Where they disagree</div>
          <ul className="mt-1 space-y-1">
            {fusion.conflicts.map((conflict) => (
              <li key={conflict.key} className="rounded-md border border-caution/30 bg-caution/5 p-2.5">
                <div className="flex items-center gap-1.5">
                  <ArrowLeftRight className="h-3.5 w-3.5 shrink-0 text-caution" aria-hidden />
                  <span className="text-xs font-medium text-content">{conflict.headline}</span>
                  <Badge variant="outline">{conflict.severity}</Badge>
                </div>
                <p className="mt-1 text-2xs leading-relaxed text-content-muted">{conflict.detail}</p>
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {fusion.vetoes.length ? (
        <div>
          <div className="label-eyebrow text-bear">Veto rules that fired</div>
          <ul className="mt-1 space-y-1">
            {fusion.vetoes.map((veto) => (
              <li key={veto.key} className="rounded-md border border-bear/30 bg-bear/5 p-2.5">
                <div className="flex items-center gap-1.5">
                  <Ban className="h-3.5 w-3.5 shrink-0 text-bear" aria-hidden />
                  <span className="text-xs font-medium text-content">{veto.headline}</span>
                  <Badge variant={veto.effect === 'reject' ? 'bear' : 'caution'}>{veto.effect}</Badge>
                </div>
                <p className="mt-1 text-2xs leading-relaxed text-content-muted">{veto.detail}</p>
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {fusion.missing.length ? (
        <div>
          <div className="label-eyebrow">Signals that could not be read</div>
          <ul className="mt-1 space-y-0.5">
            {fusion.missing.map((item) => (
              <li key={item} className="text-2xs leading-relaxed text-content-faint">· {item}</li>
            ))}
          </ul>
        </div>
      ) : null}

      <details className="rounded-md border border-line bg-surface-raised/40 p-2.5">
        <summary className="cursor-pointer text-2xs font-medium text-content-muted">
          How the signals are combined
        </summary>
        <p className="mt-1.5 text-2xs leading-relaxed text-content-faint">{fusion.methodology}</p>
        <p className="mt-1.5 text-2xs leading-relaxed text-content-faint">{fusion.explanation}</p>
      </details>
    </div>
  )
}
