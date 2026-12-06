import { cn } from '@/lib/utils'
import { signedRupees } from '@/lib/money'
import type { LedgerEntry } from '@/types/portfolio'

const KIND_LABEL: Record<string, string> = {
  DEPOSIT: 'Deposit',
  WITHDRAWAL: 'Withdrawal',
  TRADE_ENTRY: 'Trade entry',
  TRADE_EXIT: 'Trade exit',
  CHARGE: 'Charge',
  ADJUSTMENT: 'Adjustment',
}

/** The transaction ledger — the source of truth for cash. */
export function LedgerTable({ entries }: { entries: LedgerEntry[] }) {
  if (!entries.length) {
    return <p className="text-sm text-content-muted">No transactions yet.</p>
  }
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[640px] border-collapse text-xs">
        <thead>
          <tr className="border-b border-line text-left label-eyebrow">
            <th className="py-2 pr-3 font-medium">When</th>
            <th className="py-2 pr-3 font-medium">Type</th>
            <th className="py-2 pr-3 font-medium">Symbol</th>
            <th className="py-2 pr-3 font-medium">Reason</th>
            <th className="py-2 pr-3 text-right font-medium">Cash effect</th>
          </tr>
        </thead>
        <tbody>
          {entries.map((e) => (
            <tr key={e.idempotency_key} className="border-b border-line/60">
              <td className="py-1.5 pr-3 text-content-muted">{e.at.slice(0, 10)}</td>
              <td className="py-1.5 pr-3">{KIND_LABEL[e.kind] ?? e.kind}</td>
              <td className="py-1.5 pr-3">{e.symbol ?? '—'}</td>
              <td className="py-1.5 pr-3 text-content-muted">{e.reason}</td>
              <td className={cn('tabular py-1.5 pr-3 text-right', e.cash_delta >= 0 ? 'text-bull' : 'text-bear')}>
                {signedRupees(e.cash_delta)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
