/**
 * Exit / Partial Sell modal.
 * Lets user close all or sell partial shares with an exit price.
 */
import { useState } from 'react'
import { X } from 'lucide-react'
import { api, ApiError } from '@/lib/api'
import { rupees } from '@/lib/money'
import type { Position } from '@/types/portfolio'

export function ExitHoldingModal({
  position,
  onClose,
  onDone,
}: {
  position: Position
  onClose: () => void
  onDone: () => void
}) {
  const [qty, setQty] = useState(String(position.remaining_quantity))
  const [price, setPrice] = useState('')
  const [notes, setNotes] = useState('')
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)

  const submit = async () => {
    setErr(null)
    const qtyN = parseInt(qty, 10)
    const priceN = parseFloat(price)
    if (isNaN(qtyN) || qtyN <= 0 || qtyN > position.remaining_quantity) {
      setErr(`Quantity must be 1 – ${position.remaining_quantity}`)
      return
    }
    if (isNaN(priceN) || priceN <= 0) {
      setErr('Enter a valid exit price')
      return
    }
    if (!position.position_id) { setErr('Position ID missing'); return }
    setBusy(true)
    try {
      await api.exitPosition(position.position_id, {
        exit_price: priceN,
        quantity: qtyN,
        reason: notes || undefined,
      })
      onDone()
    } catch (ex) {
      setErr(ex instanceof ApiError ? ex.message : 'Exit failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 px-4">
      <div className="w-full max-w-sm rounded-xl border border-line bg-base p-6 shadow-xl">
        <div className="mb-4 flex items-start justify-between">
          <div>
            <h2 className="font-semibold text-content">Sell {position.symbol}</h2>
            <p className="text-sm text-content-muted">
              Holding {position.remaining_quantity} shares · avg {rupees(position.average_entry_price, 2)}
            </p>
          </div>
          <button onClick={onClose} className="rounded p-1 text-content-muted hover:text-content">
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="space-y-3">
          <label className="block">
            <span className="label-eyebrow mb-1 block">Quantity to sell</span>
            <input
              type="number"
              min={1}
              max={position.remaining_quantity}
              value={qty}
              onChange={e => setQty(e.target.value)}
              className="w-full rounded-lg border border-line bg-base px-3 py-2 text-sm text-content focus:border-accent focus:outline-none"
            />
            <p className="mt-0.5 text-xs text-content-faint">
              Max {position.remaining_quantity} shares
            </p>
          </label>

          <label className="block">
            <span className="label-eyebrow mb-1 block">Exit price (₹)</span>
            <input
              type="number"
              min="0.01"
              step="0.01"
              value={price}
              onChange={e => setPrice(e.target.value)}
              placeholder="Market / limit price"
              className="w-full rounded-lg border border-line bg-base px-3 py-2 text-sm text-content focus:border-accent focus:outline-none"
            />
          </label>

          <label className="block">
            <span className="label-eyebrow mb-1 block">Notes (optional)</span>
            <input
              type="text"
              value={notes}
              onChange={e => setNotes(e.target.value)}
              placeholder="e.g. target hit, stop triggered"
              className="w-full rounded-lg border border-line bg-base px-3 py-2 text-sm text-content focus:border-accent focus:outline-none"
            />
          </label>
        </div>

        {err && <p className="mt-3 rounded bg-bear/10 px-3 py-2 text-sm text-bear">{err}</p>}

        <div className="mt-5 flex gap-2">
          <button onClick={onClose} className="flex-1 rounded-lg border border-line py-2 text-sm text-content-muted hover:bg-surface-raised hover:text-content">
            Cancel
          </button>
          <button
            onClick={() => void submit()}
            disabled={busy}
            className="flex-1 rounded-lg bg-bear py-2 text-sm font-medium text-white hover:bg-bear/90 disabled:opacity-50"
          >
            {busy ? 'Selling…' : `Sell ${qty || '?'} shares`}
          </button>
        </div>
      </div>
    </div>
  )
}
