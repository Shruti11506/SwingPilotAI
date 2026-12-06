import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'
import type { Budget } from '@/types/decision'

function rupees(value: number | null | undefined): string {
  if (value === null || value === undefined) return '—'
  return `₹${value.toLocaleString('en-IN', { maximumFractionDigits: 2 })}`
}

/**
 * Budget feasibility and the outcome at each level.
 *
 * Gross, estimated charges and estimated net are three separate columns on
 * purpose: a single "profit" number that quietly mixes them is the figure a
 * reader would act on, and it would be wrong.
 */
export function BudgetPanel({ budget }: { budget: Budget }) {
  if (!budget.feasible) {
    return (
      <div className="rounded-md border border-caution/30 bg-caution/5 p-3">
        <div className="label-eyebrow text-caution">No feasible position</div>
        <ul className="mt-1.5 space-y-1">
          {budget.reasons_infeasible.map((reason) => (
            <li key={reason} className="text-2xs leading-relaxed text-content-muted">{reason}</li>
          ))}
        </ul>
      </div>
    )
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-1.5">
        <Badge variant="accent">{budget.shares} share(s)</Badge>
        <Badge variant="outline">{rupees(budget.capital_used)} used</Badge>
        <Badge variant="outline">{rupees(budget.capital_unused)} unused</Badge>
        {budget.utilisation_pct !== null ? (
          <Badge variant="neutral">{budget.utilisation_pct.toFixed(1)}% of capital</Badge>
        ) : null}
        {budget.within_max_loss === false ? (
          <Badge variant="bear">above the stated maximum loss</Badge>
        ) : budget.within_max_loss === true ? (
          <Badge variant="bull">within the stated maximum loss</Badge>
        ) : null}
      </div>

      <p className="text-2xs leading-relaxed text-content-muted">{budget.summary}</p>

      <div className="overflow-x-auto">
        <table className="w-full text-2xs">
          <thead>
            <tr className="border-b border-line text-left text-content-faint">
              <th className="py-1.5 pr-2 font-medium">If price reaches</th>
              <th className="py-1.5 pr-2 text-right font-medium">Price</th>
              <th className="py-1.5 pr-2 text-right font-medium">Gross</th>
              <th className="py-1.5 pr-2 text-right font-medium">Est. charges</th>
              <th className="py-1.5 pr-2 text-right font-medium">Est. net</th>
              <th className="py-1.5 text-right font-medium">On capital used</th>
            </tr>
          </thead>
          <tbody>
            {budget.outcomes.map((outcome) => (
              <tr key={outcome.label} className="border-b border-line last:border-0">
                <td className="py-1.5 pr-2 text-content">{outcome.label}</td>
                <td className="tabular py-1.5 pr-2 text-right text-content">
                  {outcome.price === null ? '—' : outcome.price.toFixed(2)}
                </td>
                <td
                  className={cn(
                    'tabular py-1.5 pr-2 text-right',
                    (outcome.gross_pnl ?? 0) >= 0 ? 'text-bull' : 'text-bear',
                  )}
                >
                  {rupees(outcome.gross_pnl)}
                </td>
                <td className="tabular py-1.5 pr-2 text-right text-content-faint">
                  {rupees(outcome.estimated_charges)}
                </td>
                <td
                  className={cn(
                    'tabular py-1.5 pr-2 text-right',
                    (outcome.estimated_net_pnl ?? 0) >= 0 ? 'text-bull' : 'text-bear',
                  )}
                >
                  {rupees(outcome.estimated_net_pnl)}
                </td>
                <td className="tabular py-1.5 text-right text-content-muted">
                  {outcome.gross_pct_on_capital_used === null
                    ? '—'
                    : `${outcome.gross_pct_on_capital_used.toFixed(2)}%`}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <ul className="space-y-0.5">
        {budget.outcomes.map((outcome) => (
          <li key={`${outcome.label}-note`} className="text-2xs leading-relaxed text-content-faint">
            {outcome.label}: {outcome.assumption}
          </li>
        ))}
      </ul>

      {budget.notes.map((note) => (
        <p key={note} className="text-2xs leading-relaxed text-content-muted">{note}</p>
      ))}

      {budget.charges ? (
        <details className="rounded-md border border-line bg-surface-raised/40 p-2.5">
          <summary className="cursor-pointer text-2xs font-medium text-content-muted">
            Estimated charge breakdown
          </summary>
          <div className="mt-1.5 grid gap-x-4 gap-y-0.5 sm:grid-cols-2">
            {(
              [
                ['Brokerage', budget.charges.brokerage],
                ['STT', budget.charges.stt],
                ['Exchange', budget.charges.exchange],
                ['SEBI', budget.charges.sebi],
                ['Stamp duty', budget.charges.stamp_duty],
                ['GST', budget.charges.gst],
                ['DP charges', budget.charges.dp_charges],
                ['Assumed slippage', budget.charges.slippage],
              ] as const
            ).map(([label, value]) => (
              <div key={label} className="flex justify-between gap-2 text-2xs">
                <span className="text-content-muted">{label}</span>
                <span className="tabular text-content">{rupees(value)}</span>
              </div>
            ))}
          </div>
          <p className="mt-1.5 text-2xs leading-relaxed text-content-faint">{budget.charges.note}</p>
        </details>
      ) : null}

      <p className="rounded-md border border-caution/30 bg-caution/5 px-2.5 py-2 text-2xs leading-relaxed text-content-muted">
        {budget.disclaimer}
      </p>
    </div>
  )
}
