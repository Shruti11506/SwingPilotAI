import { cn } from '@/lib/utils'
import { pnlTone, rupees, signedRupees } from '@/lib/money'
import type { CapitalSummary } from '@/types/portfolio'

function Stat({ label, value, tone, hint }: { label: string; value: string; tone?: string; hint?: string }) {
  return (
    <div className="rounded-md border border-line bg-surface p-2.5">
      <div className="label-eyebrow truncate">{label}</div>
      <div className={cn('tabular mt-0.5 text-sm font-medium', tone ?? 'text-content')}>{value}</div>
      {hint ? <div className="mt-0.5 text-2xs text-content-faint">{hint}</div> : null}
    </div>
  )
}

/** The capital picture: equity, cash, invested, realized/unrealized, utilisation. */
export function CapitalCards({ account }: { account: CapitalSummary }) {
  return (
    <div className="space-y-2">
      <div className="grid gap-2 grid-cols-2 lg:grid-cols-4">
        <Stat label="Total equity" value={rupees(account.total_equity)} tone="text-content" />
        <Stat label="Available cash" value={rupees(account.available_cash)} />
        <Stat label="Invested" value={rupees(account.invested_capital)}
          hint={account.capital_utilization_pct !== null ? `${account.capital_utilization_pct.toFixed(0)}% utilised` : undefined} />
        <Stat label="Net contributed" value={rupees(account.net_contributed)} />
        <Stat label="Realized P&L" value={signedRupees(account.realized_pnl)} tone={pnlTone(account.realized_pnl)} />
        <Stat label="Unrealized P&L" value={account.unrealized_pnl === null ? '—' : signedRupees(account.unrealized_pnl)}
          tone={pnlTone(account.unrealized_pnl)} />
        <Stat label="Reserved" value={rupees(account.reserved_capital)} />
        <Stat label="Est. charges paid" value={rupees(account.total_charges)} tone="text-content-muted" />
      </div>
      {account.note ? (
        <p className="text-2xs leading-relaxed text-content-faint">{account.note}</p>
      ) : null}
    </div>
  )
}
