import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'
import type { TradePlan } from '@/types/decision'

function Level({
  label,
  value,
  basis,
  tone,
}: {
  label: string
  value: number | null
  basis?: string
  tone?: string
}) {
  return (
    <div className="rounded-md border border-line bg-surface p-2.5">
      <div className="label-eyebrow">{label}</div>
      <div className={cn('tabular mt-0.5 text-sm font-medium', tone ?? 'text-content')}>
        {value === null ? '—' : value.toFixed(2)}
      </div>
      {basis ? (
        <p className="mt-1 text-2xs leading-relaxed text-content-faint">{basis}</p>
      ) : null}
    </div>
  )
}

/**
 * The conditional plan: entry trigger, stop, targets and the arithmetic.
 *
 * When no plan validated, this card shows the refusal reasons instead of empty
 * level boxes - an empty entry field next to a stop and a target reads as a
 * plan with missing data rather than as a plan that was declined.
 */
export function TradePlanCard({ plan }: { plan: TradePlan }) {
  const hasLevels = plan.entry_zone_low !== null || plan.stop_loss !== null

  if (!hasLevels) {
    return (
      <div className="rounded-md border border-line bg-surface-raised/40 p-3">
        <div className="label-eyebrow">No trade plan was produced</div>
        <p className="mt-1.5 text-2xs leading-relaxed text-content-muted">
          {plan.entry_rationale ||
            'No entry, stop and target combination passed validation, so none is shown.'}
        </p>
      </div>
    )
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-1.5">
        {plan.setup_name ? <Badge variant="accent">{plan.setup_name}</Badge> : null}
        {plan.setup_status ? <Badge variant="outline">{plan.setup_status}</Badge> : null}
        {plan.setup_quality ? <Badge variant="neutral">{plan.setup_quality} quality</Badge> : null}
        {plan.meets_risk_reward_threshold === true ? (
          <Badge variant="bull">clears its risk/reward threshold</Badge>
        ) : plan.meets_risk_reward_threshold === false ? (
          <Badge variant="bear">below its risk/reward threshold</Badge>
        ) : null}
      </div>

      <div className="grid gap-2 grid-cols-2 lg:grid-cols-4">
        <Level
          label="Entry zone"
          value={plan.entry_zone_low}
          basis={
            plan.entry_zone_high !== null && plan.entry_zone_low !== plan.entry_zone_high
              ? `up to ${plan.entry_zone_high.toFixed(2)}`
              : undefined
          }
        />
        <Level label="Stop loss" value={plan.stop_loss} tone="text-bear" />
        <Level label="Target 1" value={plan.target1} tone="text-bull" />
        <Level label="Target 2" value={plan.target2} tone="text-bull" />
      </div>

      {plan.entry_trigger ? (
        <div className="rounded-md border border-accent/25 bg-accent-soft/40 p-2.5">
          <div className="label-eyebrow text-accent-deep">Entry trigger</div>
          <p className="mt-1 text-xs leading-relaxed text-content">{plan.entry_trigger}</p>
          {plan.entry_rationale ? (
            <p className="mt-1 text-2xs leading-relaxed text-content-muted">{plan.entry_rationale}</p>
          ) : null}
        </div>
      ) : null}

      {plan.confirmation_conditions.length ? (
        <div>
          <div className="label-eyebrow">Confirmation conditions</div>
          <ul className="mt-1 space-y-0.5">
            {plan.confirmation_conditions.map((item) => (
              <li key={item} className="text-2xs leading-relaxed text-content-muted">· {item}</li>
            ))}
          </ul>
        </div>
      ) : null}

      <div className="grid gap-2 sm:grid-cols-2">
        <div className="rounded-md border border-line bg-surface p-2.5">
          <div className="label-eyebrow">Why this stop</div>
          <p className="mt-1 text-2xs leading-relaxed text-content-muted">{plan.stop_rationale}</p>
        </div>
        <div className="rounded-md border border-line bg-surface p-2.5">
          <div className="label-eyebrow">Why these targets</div>
          <p className="mt-1 text-2xs leading-relaxed text-content-muted">{plan.target_rationale}</p>
        </div>
      </div>

      <div className="grid gap-2 grid-cols-2 lg:grid-cols-4">
        <Level label="Risk a share" value={plan.risk_per_share} tone="text-bear" />
        <Level label="Reward a share" value={plan.reward_per_share} tone="text-bull" />
        <div className="rounded-md border border-line bg-surface p-2.5">
          <div className="label-eyebrow">Risk / reward</div>
          <div className="tabular mt-0.5 text-sm font-medium text-content">
            {plan.risk_reward === null ? '—' : `${plan.risk_reward.toFixed(2)}:1`}
          </div>
          {plan.risk_reward_worst_fill !== null ? (
            <p className="mt-1 text-2xs leading-relaxed text-content-faint">
              {plan.risk_reward_worst_fill.toFixed(2)}:1 at the worst fill
            </p>
          ) : null}
        </div>
        <div className="rounded-md border border-line bg-surface p-2.5">
          <div className="label-eyebrow">Distance</div>
          <div className="tabular mt-0.5 text-sm font-medium text-content">
            {plan.risk_pct === null ? '—' : `${plan.risk_pct.toFixed(2)}%`}
          </div>
          <p className="mt-1 text-2xs leading-relaxed text-content-faint">
            {plan.reward_pct === null ? 'to stop' : `to stop; ${plan.reward_pct.toFixed(2)}% to target 1`}
          </p>
        </div>
      </div>

      {plan.risk_reward_summary ? (
        <p className="text-2xs leading-relaxed text-content-muted">{plan.risk_reward_summary}</p>
      ) : null}

      {plan.invalidation.length ? (
        <div className="rounded-md border border-bear/25 bg-bear/5 p-2.5">
          <div className="label-eyebrow text-bear">What invalidates this trade</div>
          <ul className="mt-1 space-y-0.5">
            {plan.invalidation.map((item) => (
              <li key={item} className="text-2xs leading-relaxed text-content-muted">· {item}</li>
            ))}
          </ul>
        </div>
      ) : null}

      <p className="text-2xs leading-relaxed text-content-faint">
        {plan.waiting_or_entering}
      </p>
    </div>
  )
}
