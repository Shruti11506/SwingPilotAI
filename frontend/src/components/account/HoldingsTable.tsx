/**
 * My Holdings table — shown on the home page.
 * Each row is inline-editable: stop-loss, target, notes.
 * Shows current market price, unrealized P&L, staleness.
 */
import { useState, useCallback } from 'react'
import { Pencil, Check, X, ChevronRight, Plus, Minus } from 'lucide-react'
import { cn } from '@/lib/utils'
import { pnlTone, pct, rupees, signedRupees } from '@/lib/money'
import { api, ApiError } from '@/lib/api'
import { Badge } from '@/components/ui/badge'
import type { Position } from '@/types/portfolio'
import { ExitHoldingModal } from './ExitHoldingModal'

interface EditState {
  stop: string
  target1: string
  target2: string
}

function InlineEdit({
  position,
  onSaved,
}: {
  position: Position
  onSaved: () => void
}) {
  const [editing, setEditing] = useState(false)
  const [form, setForm] = useState<EditState>({
    stop: position.stop_loss?.toString() ?? '',
    target1: position.target1?.toString() ?? '',
    target2: position.target2?.toString() ?? '',
  })
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)

  const save = useCallback(async () => {
    if (!position.position_id) return
    setBusy(true); setErr(null)
    try {
      const stop = form.stop ? parseFloat(form.stop) : undefined
      const t1 = form.target1 ? parseFloat(form.target1) : undefined
      const t2 = form.target2 ? parseFloat(form.target2) : undefined
      if (stop !== undefined && stop <= 0) { setErr('Stop must be positive'); setBusy(false); return }
      if (stop !== position.stop_loss) {
        await api.updateStop(position.position_id, stop ?? 0.01, 'user edit')
      }
      if (t1 !== position.target1 || t2 !== position.target2) {
        await api.updateTargets(position.position_id, t1, t2)
      }
      setEditing(false)
      onSaved()
    } catch (ex) {
      setErr(ex instanceof ApiError ? ex.message : 'Save failed')
    } finally {
      setBusy(false)
    }
  }, [form, position, onSaved])

  if (!editing) {
    return (
      <button
        onClick={() => setEditing(true)}
        className="mt-1 inline-flex items-center gap-1 rounded-md px-2 py-1 text-2xs text-content-faint transition-all duration-150 hover:bg-accent-soft/80 hover:text-accent"
        title="Edit stop / targets"
      >
        <Pencil className="h-2.5 w-2.5" />
        <span>Edit</span>
      </button>
    )
  }

  return (
    <div className="mt-2 space-y-1.5 rounded-lg border border-line/60 bg-base p-2">
      <div className="grid grid-cols-3 gap-1.5">
        {[
          { label: 'Stop', key: 'stop' as const },
          { label: 'T1', key: 'target1' as const },
          { label: 'T2', key: 'target2' as const },
        ].map(({ label, key }) => (
          <label key={key} className="block">
            <span className="text-2xs font-medium text-content-faint">{label}</span>
            <input
              type="number"
              min="0.01"
              step="0.01"
              value={form[key]}
              onChange={e => setForm(f => ({ ...f, [key]: e.target.value }))}
              className="mt-0.5 w-full rounded border border-line bg-surface px-1.5 py-1 text-xs text-content focus:border-accent focus:outline-none focus:ring-1 focus:ring-accent/20"
              placeholder="—"
            />
          </label>
        ))}
      </div>
      {err && <p className="text-2xs text-bear">{err}</p>}
      <div className="flex gap-1.5">
        <button onClick={() => void save()} disabled={busy}
          className="flex items-center gap-1 rounded-md bg-accent px-2.5 py-1 text-2xs font-medium text-white transition-colors hover:bg-accent-deep disabled:opacity-50">
          <Check className="h-2.5 w-2.5" />{busy ? 'Saving…' : 'Save'}
        </button>
        <button onClick={() => { setEditing(false); setErr(null) }}
          className="flex items-center gap-1 rounded-md border border-line px-2.5 py-1 text-2xs text-content-muted transition-colors hover:bg-surface-raised hover:text-content">
          <X className="h-2.5 w-2.5" />Cancel
        </button>
      </div>
    </div>
  )
}

export function HoldingsTable({
  positions,
  onRefresh,
  onAddMore,
}: {
  positions: Position[]
  onRefresh: () => void
  onAddMore?: (p: Position) => void
}) {
  const [exitPos, setExitPos] = useState<Position | null>(null)

  if (positions.length === 0) return null

  return (
    <>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[820px] border-collapse text-xs">
          <thead>
            <tr className="border-b-2 border-line bg-surface/50">
              <th className="py-3 pl-4 pr-3 text-left label-eyebrow font-semibold text-content-muted">Stock</th>
              <th className="py-3 pr-4 text-right label-eyebrow font-semibold text-content-muted">Qty</th>
              <th className="py-3 pr-4 text-right label-eyebrow font-semibold text-content-muted">Avg price</th>
              <th className="py-3 pr-4 text-right label-eyebrow font-semibold text-content-muted">Invested</th>
              <th className="py-3 pr-4 text-right label-eyebrow font-semibold text-content-muted">Mark</th>
              <th className="py-3 pr-4 text-right label-eyebrow font-semibold text-content-muted">Value</th>
              <th className="py-3 pr-4 text-right label-eyebrow font-semibold text-content-muted">P&L</th>
              <th className="py-3 pr-4 label-eyebrow font-semibold text-content-muted">Stop / Targets</th>
              <th className="py-3 pr-4 label-eyebrow font-semibold text-content-muted">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line/40">
            {positions.map(p => {
              const isStale = p.price_stale
              return (
                <tr
                  key={p.position_id ?? p.symbol}
                  className="group transition-colors duration-100 hover:bg-accent-soft/30"
                >
                  {/* Stock */}
                  <td className="py-3.5 pl-4 pr-3">
                    <div className="font-semibold text-content">{p.symbol}</div>
                    {p.name && (
                      <div className="mt-0.5 text-2xs text-content-muted truncate max-w-[130px]">{p.name}</div>
                    )}
                    <div className="text-2xs text-content-faint">{p.exchange}</div>
                  </td>

                  {/* Qty */}
                  <td className="py-3.5 pr-4 text-right font-semibold tabular-nums text-content">
                    {p.remaining_quantity}
                  </td>

                  {/* Avg price */}
                  <td className="py-3.5 pr-4 text-right tabular-nums text-content-muted">
                    {rupees(p.average_entry_price, 2)}
                  </td>

                  {/* Invested */}
                  <td className="py-3.5 pr-4 text-right tabular-nums font-medium text-content">
                    {rupees(p.invested_amount)}
                  </td>

                  {/* Mark (current price) */}
                  <td className="py-3.5 pr-4 text-right tabular-nums">
                    {p.current_price !== null ? (
                      <div className="flex flex-col items-end gap-0.5">
                        <span className="font-medium text-content">{rupees(p.current_price, 2)}</span>
                        {isStale && (
                          <Badge variant="outline" className="text-2xs border-caution/40 text-caution">stale</Badge>
                        )}
                      </div>
                    ) : (
                      <span className="text-content-faint">—</span>
                    )}
                  </td>

                  {/* Value */}
                  <td className="py-3.5 pr-4 text-right tabular-nums font-medium text-content">
                    {rupees(p.market_value)}
                  </td>

                  {/* P&L */}
                  <td className="py-3.5 pr-4 text-right tabular-nums">
                    <div className={cn('font-semibold', pnlTone(p.unrealized_pnl))}>
                      {signedRupees(p.unrealized_pnl)}
                    </div>
                    {p.return_pct !== null && (
                      <div className={cn('text-2xs mt-0.5', pnlTone(p.return_pct))}>{pct(p.return_pct)}</div>
                    )}
                  </td>

                  {/* Stop / Targets — editable */}
                  <td className="py-3.5 pr-4">
                    <div className="text-2xs space-y-1">
                      {p.stop_loss !== null && (
                        <div className="flex items-center gap-1.5">
                          <span className="w-4 shrink-0 font-medium text-content-faint">SL</span>
                          <span className={cn('tabular-nums', p.stop_breached ? 'text-bear font-semibold' : 'text-content-muted')}>
                            {rupees(p.stop_loss, 2)}
                          </span>
                        </div>
                      )}
                      {p.target1 !== null && (
                        <div className="flex items-center gap-1.5">
                          <span className="w-4 shrink-0 font-medium text-content-faint">T1</span>
                          <span className="tabular-nums text-content-muted">{rupees(p.target1, 2)}</span>
                        </div>
                      )}
                      {p.target2 !== null && (
                        <div className="flex items-center gap-1.5">
                          <span className="w-4 shrink-0 font-medium text-content-faint">T2</span>
                          <span className="tabular-nums text-content-muted">{rupees(p.target2, 2)}</span>
                        </div>
                      )}
                    </div>
                    {p.position_id && <InlineEdit position={p} onSaved={onRefresh} />}
                  </td>

                  {/* Actions */}
                  <td className="py-3.5 pr-4">
                    <div className="flex items-center gap-1.5">
                      {onAddMore && (
                        <button
                          onClick={() => onAddMore(p)}
                          title="Add more shares"
                          className="rounded-md p-1.5 text-content-faint transition-all duration-150 hover:bg-accent-soft/80 hover:text-accent"
                        >
                          <Plus className="h-3.5 w-3.5" />
                        </button>
                      )}
                      <button
                        onClick={() => setExitPos(p)}
                        title="Sell / Exit position"
                        className="rounded-md p-1.5 text-content-faint transition-all duration-150 hover:bg-bear/10 hover:text-bear"
                      >
                        <Minus className="h-3.5 w-3.5" />
                      </button>
                      <ChevronRight className="h-3.5 w-3.5 text-content-faint opacity-0 transition-opacity duration-150 group-hover:opacity-100" />
                    </div>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>

      {exitPos && (
        <ExitHoldingModal
          position={exitPos}
          onClose={() => setExitPos(null)}
          onDone={() => { setExitPos(null); onRefresh() }}
        />
      )}
    </>
  )
}
