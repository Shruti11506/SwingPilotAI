import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'
import type { PositionSizing, RiskAssessment } from '@/types/risk'

function rupees(value: number | null | undefined): string {
  if (value === null || value === undefined) return '—'
  return `₹${value.toLocaleString('en-IN', { maximumFractionDigits: 2 })}`
}

/**
 * The sizing result: every constraint ceiling, the binding one, and the net
 * arithmetic. The constraint that limited the size is highlighted, so the
 * answer to "why only this many shares?" is visible rather than buried.
 */
export function SizingResult({ sizing }: { sizing: PositionSizing }) {
  if (!sizing.approved) {
    return (
      <div className="rounded-md border border-bear/30 bg-bear/5 p-3">
        <div className="label-eyebrow text-bear">No position permitted</div>
        <p className="mt-1.5 text-2xs leading-relaxed text-content-muted">
          {sizing.rejection_reason ?? sizing.explanation}
        </p>
      </div>
    )
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-1.5">
        <Badge variant="accent">{sizing.final_quantity} share(s)</Badge>
        <Badge variant="outline">{rupees(sizing.capital_required)} capital</Badge>
        <Badge variant="outline">{rupees(sizing.planned_risk)} planned risk</Badge>
        {sizing.limiting_constraint ? (
          <Badge variant="caution">limited by {sizing.limiting_constraint.replace(/_/g, ' ')}</Badge>
        ) : null}
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-2xs">
          <thead>
            <tr className="border-b border-line text-left text-content-faint">
              <th className="py-1.5 pr-2 font-medium">Constraint</th>
              <th className="py-1.5 pr-2 text-right font-medium">Max shares</th>
              <th className="py-1.5 font-medium">Detail</th>
            </tr>
          </thead>
          <tbody>
            {sizing.ceilings.map((ceiling) => {
              const binding = ceiling.key === sizing.limiting_constraint
              return (
                <tr
                  key={ceiling.key}
                  className={cn('border-b border-line last:border-0', binding && 'bg-caution/5')}
                >
                  <td className="py-1.5 pr-2 text-content">
                    {ceiling.label}
                    {binding ? <span className="ml-1 text-caution">← binding</span> : null}
                  </td>
                  <td className="tabular py-1.5 pr-2 text-right text-content">
                    {!ceiling.applied ? 'n/a' : ceiling.max_quantity === null ? '—' : ceiling.max_quantity}
                  </td>
                  <td className="py-1.5 text-content-faint">{ceiling.detail}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>

      <div className="grid gap-2 grid-cols-2 lg:grid-cols-4">
        {(
          [
            ['Capital required', sizing.capital_required],
            ['Remaining capital', sizing.remaining_capital],
            ['Estimated charges', sizing.estimated_charges],
            ['Effective risk', sizing.effective_risk],
          ] as const
        ).map(([label, value]) => (
          <div key={label} className="rounded-md border border-line bg-surface p-2.5">
            <div className="label-eyebrow">{label}</div>
            <div className="tabular mt-0.5 text-sm font-medium text-content">{rupees(value)}</div>
          </div>
        ))}
      </div>

      {sizing.net ? (
        <div className="rounded-md border border-line bg-surface-raised/40 p-2.5">
          <div className="label-eyebrow">Net risk and reward (estimated)</div>
          <div className="mt-1 grid gap-x-4 gap-y-0.5 text-2xs sm:grid-cols-2">
            <span className="text-content-muted">
              Gross risk at stop: <span className="tabular text-content">{rupees(sizing.net.gross_risk)}</span>
            </span>
            <span className="text-content-muted">
              Net risk at stop: <span className="tabular text-bear">{rupees(sizing.net.net_risk_at_stop)}</span>
            </span>
            {sizing.net.target1_net_reward !== null ? (
              <span className="text-content-muted">
                Net reward at T1: <span className="tabular text-bull">{rupees(sizing.net.target1_net_reward)}</span>
              </span>
            ) : null}
            {sizing.net.break_even_price !== null ? (
              <span className="text-content-muted">
                Break-even: <span className="tabular text-content">{rupees(sizing.net.break_even_price)}</span>
              </span>
            ) : null}
          </div>
          <p className="mt-1.5 text-2xs leading-relaxed text-content-faint">{sizing.net.note}</p>
        </div>
      ) : null}

      <p className="text-2xs leading-relaxed text-content-muted">{sizing.explanation}</p>
    </div>
  )
}

/** The stress ladder from an assessment, if present. */
export function StressLadder({ assessment }: { assessment: RiskAssessment }) {
  const stress = assessment.stress
  if (!stress || !stress.outcomes.length) return null
  return (
    <div className="space-y-2">
      <div className="label-eyebrow">Stress scenarios (hypothetical)</div>
      <div className="overflow-x-auto">
        <table className="w-full text-2xs">
          <thead>
            <tr className="border-b border-line text-left text-content-faint">
              <th className="py-1.5 pr-2 font-medium">Scenario</th>
              <th className="py-1.5 pr-2 text-right font-medium">Beyond stop</th>
              <th className="py-1.5 pr-2 text-right font-medium">Exit</th>
              <th className="py-1.5 pr-2 text-right font-medium">Gross loss</th>
              <th className="py-1.5 text-right font-medium">Est. net loss</th>
            </tr>
          </thead>
          <tbody>
            {stress.outcomes.map((o) => (
              <tr key={o.scenario} className="border-b border-line last:border-0">
                <td className="py-1.5 pr-2 text-content">{o.scenario.replace(/_/g, ' ')}</td>
                <td className="tabular py-1.5 pr-2 text-right text-content-muted">{o.adverse_move_pct}%</td>
                <td className="tabular py-1.5 pr-2 text-right text-content">{rupees(o.exit_price)}</td>
                <td className="tabular py-1.5 pr-2 text-right text-bear">{rupees(o.gross_loss)}</td>
                <td className="tabular py-1.5 text-right text-bear">{rupees(o.estimated_net_loss)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="text-2xs leading-relaxed text-content-faint">{stress.disclaimer}</p>
    </div>
  )
}
