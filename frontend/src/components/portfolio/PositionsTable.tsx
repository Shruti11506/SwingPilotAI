import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'
import { pnlTone, pct, rupees, signedRupees } from '@/lib/money'
import type { Position } from '@/types/portfolio'

const STATUS_TONE: Record<string, string> = {
  OPEN: 'border-accent/40 text-accent-deep',
  PARTIALLY_EXITED: 'border-caution/40 text-caution',
  TARGET_REACHED: 'border-bull/40 text-bull',
  STOP_TRIGGERED: 'border-bear/40 text-bear',
  CLOSED: 'border-line text-content-muted',
  CANCELLED: 'border-line text-content-muted',
  INVALIDATED: 'border-line text-content-muted',
}

function StatusBadge({ status }: { status: string }) {
  return (
    <Badge variant="outline" className={cn('text-2xs', STATUS_TONE[status] ?? 'border-line')}>
      {status.replace(/_/g, ' ').toLowerCase()}
    </Badge>
  )
}

/** Open- or closed-trade table. `closed` swaps the live columns for realized ones. */
export function PositionsTable({
  positions,
  onSelect,
  closed = false,
}: {
  positions: Position[]
  onSelect?: (id: number) => void
  closed?: boolean
}) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[720px] border-collapse text-xs">
        <thead>
          <tr className="border-b border-line text-left label-eyebrow">
            <th className="py-2 pr-3 font-medium">Stock</th>
            <th className="py-2 pr-3 font-medium">Qty</th>
            <th className="py-2 pr-3 font-medium">Avg entry</th>
            <th className="py-2 pr-3 font-medium">{closed ? 'Status' : 'Mark'}</th>
            <th className="py-2 pr-3 font-medium">{closed ? 'Realized' : 'Value'}</th>
            <th className="py-2 pr-3 font-medium">{closed ? 'Return' : 'Unrealized'}</th>
            <th className="py-2 pr-3 font-medium">Stop</th>
            {!closed ? <th className="py-2 pr-3 font-medium">Status</th> : null}
          </tr>
        </thead>
        <tbody>
          {positions.map((p) => {
            const pnl = closed ? p.realized_pnl : p.unrealized_pnl
            return (
              <tr
                key={p.position_id ?? p.symbol}
                className={cn('border-b border-line/60', onSelect && 'cursor-pointer hover:bg-surface')}
                onClick={onSelect && p.position_id ? () => onSelect(p.position_id as number) : undefined}
              >
                <td className="py-2 pr-3">
                  <div className="font-medium text-content">{p.symbol}</div>
                  <div className="text-2xs text-content-faint">
                    {p.source === 'ai_plan' ? 'from AI plan' : 'manual'}
                    {p.setup_type ? ` · ${p.setup_type}` : ''}
                  </div>
                </td>
                <td className="tabular py-2 pr-3">
                  {closed ? p.total_bought : p.remaining_quantity}
                </td>
                <td className="tabular py-2 pr-3">{rupees(p.average_entry_price, 2)}</td>
                <td className="tabular py-2 pr-3">
                  {closed ? <StatusBadge status={p.status} /> : (
                    <span className={cn(p.price_stale && 'text-content-muted')}>
                      {p.current_price === null ? '— n/a' : rupees(p.current_price, 2)}
                      {p.price_stale && p.current_price !== null ? ' *' : ''}
                    </span>
                  )}
                </td>
                <td className="tabular py-2 pr-3">
                  {closed ? (
                    <span className={pnlTone(pnl)}>{signedRupees(pnl)}</span>
                  ) : (
                    rupees(p.market_value)
                  )}
                </td>
                <td className={cn('tabular py-2 pr-3', pnlTone(closed ? null : pnl))}>
                  {closed ? pct(p.return_pct) : (pnl === null ? '—' : signedRupees(pnl))}
                </td>
                <td className="tabular py-2 pr-3">
                  {rupees(p.stop_loss, 2)}
                  {p.stop_breached ? <span className="ml-1 text-bear">breached</span> : null}
                </td>
                {!closed ? <td className="py-2 pr-3"><StatusBadge status={p.status} /></td> : null}
              </tr>
            )
          })}
        </tbody>
      </table>
      {positions.some((p) => p.price_stale) && !closed ? (
        <p className="mt-1.5 text-2xs text-content-faint">* last close; market data is delayed or the session is closed.</p>
      ) : null}
    </div>
  )
}
