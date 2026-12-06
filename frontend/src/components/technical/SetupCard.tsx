import { AlertTriangle, Check, Target, X } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'
import type { SetupOut, TradeLevelsOut } from '@/types/technical'

const CONFIDENCE: Record<string, 'bull' | 'caution' | 'neutral'> = {
  high: 'bull',
  medium: 'caution',
  low: 'neutral',
}

function Level({ label, value, basis }: { label: string; value: number | null; basis?: string | null }) {
  return (
    <div>
      <div className="label-eyebrow">{label}</div>
      <div className="tabular text-sm text-content">
        {value === null ? <span className="text-content-faint">—</span> : value.toLocaleString('en-IN')}
      </div>
      {basis ? <div className="mt-0.5 text-2xs leading-snug text-content-faint">{basis}</div> : null}
    </div>
  )
}

export function SetupCard({ setup, levels }: { setup: SetupOut; levels?: TradeLevelsOut }) {
  return (
    <div
      className={cn(
        'rounded-lg border px-4 py-3.5',
        setup.valid ? 'border-accent/30 bg-accent-soft/25' : 'border-line bg-surface',
      )}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <h4 className="text-sm font-semibold text-content">{setup.name}</h4>
          <Badge variant={setup.valid ? 'accent' : 'outline'}>{setup.status_label}</Badge>
        </div>
        {setup.valid ? (
          <Badge variant={CONFIDENCE[setup.confidence]}>{setup.confidence} confidence</Badge>
        ) : null}
      </div>

      {setup.evidence.length ? (
        <ul className="mt-2.5 space-y-1">
          {setup.evidence.map((e) => (
            <li key={e} className="flex items-start gap-1.5 text-2xs leading-relaxed text-content-muted">
              <Check className="mt-0.5 h-3 w-3 shrink-0 text-bull" aria-hidden />
              {e}
            </li>
          ))}
        </ul>
      ) : null}

      {setup.concerns.length ? (
        <ul className="mt-1.5 space-y-1">
          {setup.concerns.map((c) => (
            <li key={c} className="flex items-start gap-1.5 text-2xs leading-relaxed text-content-muted">
              <AlertTriangle className="mt-0.5 h-3 w-3 shrink-0 text-caution" aria-hidden />
              {c}
            </li>
          ))}
        </ul>
      ) : null}

      {setup.conditions_to_confirm.length ? (
        <div className="mt-2.5 rounded-md bg-surface-raised/60 px-2.5 py-2">
          <div className="label-eyebrow">What would confirm it</div>
          <ul className="mt-1 space-y-0.5">
            {setup.conditions_to_confirm.map((c) => (
              <li key={c} className="text-2xs leading-relaxed text-content-muted">· {c}</li>
            ))}
          </ul>
        </div>
      ) : null}

      {setup.invalidation ? (
        <p className="mt-2 flex items-start gap-1.5 text-2xs text-bear">
          <X className="mt-0.5 h-3 w-3 shrink-0" aria-hidden />
          {setup.invalidation}
        </p>
      ) : null}

      {/* Conditional levels */}
      {levels?.available ? (
        <div className="mt-3 border-t border-line pt-3">
          <div className="mb-2 flex items-center gap-1.5">
            <Target className="h-3.5 w-3.5 text-accent" aria-hidden />
            <span className="text-xs font-medium text-content">
              Hypothetical technical levels
            </span>
            {levels.risk_reward ? (
              <Badge variant={levels.risk_reward >= 2 ? 'bull' : 'neutral'}>
                {levels.risk_reward.toFixed(2)}:1 R/R
              </Badge>
            ) : null}
          </div>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <Level
              label="Entry zone"
              value={levels.entry_zone_low}
              basis={
                levels.entry_zone_high
                  ? `up to ${levels.entry_zone_high.toLocaleString('en-IN')}`
                  : undefined
              }
            />
            <Level label="Stop loss" value={levels.stop_loss} basis={levels.stop_basis} />
            <Level label="Target 1" value={levels.target1} basis={levels.target1_basis} />
            <Level label="Target 2" value={levels.target2} basis={levels.target2_basis} />
          </div>
          {levels.entry_trigger ? (
            <p className="mt-2 text-2xs text-content-muted">
              <span className="font-medium text-content">Trigger:</span> {levels.entry_trigger}
            </p>
          ) : null}
          <dl className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-2xs text-content-faint">
            <span>Risk/share {levels.risk_per_share ?? '—'}</span>
            <span>Reward/share {levels.reward_per_share ?? '—'}</span>
            <span>Stop {levels.stop_distance_pct ?? '—'}% away</span>
            <span>Entry {levels.distance_to_entry_pct ?? '—'}% from price</span>
          </dl>
          <p className="mt-2 text-2xs leading-relaxed text-content-faint">{levels.disclaimer}</p>
        </div>
      ) : levels?.refused_because.length ? (
        <div className="mt-3 border-t border-line pt-3">
          <div className="label-eyebrow mb-1">No levels produced</div>
          <ul className="space-y-0.5">
            {levels.refused_because.map((r) => (
              <li key={r} className="text-2xs leading-relaxed text-content-muted">· {r}</li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  )
}
