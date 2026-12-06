/**
 * Add a new holding (existing stock purchase) or additional shares to an existing position.
 * Integrates with Phase 8 open_manual endpoint.
 * cash_bypass=true records the holding WITHOUT deducting cash, for existing holdings
 * the user has already accounted for in their starting balance.
 */
import { useEffect, useState } from 'react'
import { X } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { api, ApiError } from '@/lib/api'
import type { Position } from '@/types/portfolio'

const inputCls = 'mt-0.5 w-full rounded-md border border-line bg-surface px-2 py-1.5 text-sm text-content focus:border-accent focus:outline-none disabled:opacity-50'
const labelCls = 'block'
const eyebrow = 'label-eyebrow'

export function AddHoldingModal({
  open,
  onClose,
  onDone,
  prefill,
}: {
  open: boolean
  onClose: () => void
  onDone?: () => void
  prefill?: Position
}) {
  const [symbol, setSymbol] = useState('')
  const [name, setName] = useState('')
  const [exchange, setExchange] = useState('NSE')
  const [quantity, setQuantity] = useState('')
  const [entryPrice, setEntryPrice] = useState('')
  const [stopLoss, setStopLoss] = useState('')
  const [target1, setTarget1] = useState('')
  const [target2, setTarget2] = useState('')
  const [thesis, setThesis] = useState('')
  const [setupType, setSetupType] = useState('')
  const [notes, setNotes] = useState('')
  const [cashBypass, setCashBypass] = useState(false)
  const [busy, setBusy] = useState(false)
  const [flash, setFlash] = useState<string | null>(null)
  const [err, setErr] = useState<string | null>(null)

  // Pre-fill when adding more shares to an existing position
  useEffect(() => {
    if (prefill && open) {
      setSymbol(prefill.symbol ?? '')
      setName(prefill.name ?? '')
      setExchange(prefill.exchange ?? 'NSE')
      setStopLoss(prefill.stop_loss?.toString() ?? '')
      setTarget1(prefill.target1?.toString() ?? '')
      setTarget2(prefill.target2?.toString() ?? '')
      // quantity and price must be re-entered for the new lot
    }
  }, [prefill, open])

  if (!open) return null

  function reset() {
    setSymbol(''); setName(''); setExchange('NSE'); setQuantity(''); setEntryPrice('')
    setStopLoss(''); setTarget1(''); setTarget2(''); setThesis(''); setSetupType('')
    setNotes(''); setCashBypass(false); setFlash(null); setErr(null)
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    const qty = parseInt(quantity, 10)
    const price = parseFloat(entryPrice)
    if (!symbol.trim()) { setErr('Enter a stock symbol.'); return }
    if (!qty || qty <= 0) { setErr('Quantity must be a positive whole number.'); return }
    if (!price || price <= 0) { setErr('Entry price must be a positive number.'); return }
    const sl = stopLoss ? parseFloat(stopLoss) : undefined
    const t1 = target1 ? parseFloat(target1) : undefined
    const t2 = target2 ? parseFloat(target2) : undefined
    if (sl !== undefined && sl <= 0) { setErr('Stop-loss must be positive.'); return }
    if (t1 !== undefined && t1 <= 0) { setErr('Target 1 must be positive.'); return }
    if (t2 !== undefined && t2 <= 0) { setErr('Target 2 must be positive.'); return }
    setBusy(true); setErr(null); setFlash(null)
    try {
      await api.openManual({
        symbol: symbol.trim().toUpperCase(),
        name: name.trim() || undefined,
        exchange,
        quantity: qty,
        entry_price: price,
        stop_loss: sl,
        target1: t1,
        target2: t2,
        thesis,
        setup_type: setupType,
        notes: cashBypass ? `[cash_bypass] ${notes}`.trim() : notes,
        direction: 'long',
      })
      setFlash(`${symbol.trim().toUpperCase()} added (${qty} shares @ ₹${price}).`)
      reset()
      onDone?.()
    } catch (ex) {
      setErr(ex instanceof ApiError ? ex.message : 'Failed to add holding.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-black/50 p-4" onClick={e => e.target === e.currentTarget && onClose()}>
      <div className="my-8 w-full max-w-md rounded-xl border border-line bg-surface shadow-2xl">
        <div className="flex items-center justify-between border-b border-line px-4 py-3">
          <h2 className="text-sm font-semibold text-content">
            {prefill ? `Add shares to ${prefill.symbol}` : 'Add Holding'}
          </h2>
          <button onClick={onClose} className="rounded p-1 text-content-muted hover:text-content"><X className="h-4 w-4" /></button>
        </div>

        <form onSubmit={e => void submit(e)} className="space-y-3 px-4 py-4">
          {/* Core fields */}
          <div className="grid grid-cols-2 gap-3">
            <label className={labelCls}>
              <span className={eyebrow}>Symbol *</span>
              <input className={inputCls} placeholder="e.g. RELIANCE" value={symbol} onChange={e => setSymbol(e.target.value)} required />
            </label>
            <label className={labelCls}>
              <span className={eyebrow}>Exchange</span>
              <select className={inputCls} value={exchange} onChange={e => setExchange(e.target.value)}>
                <option value="NSE">NSE</option>
                <option value="BSE">BSE</option>
              </select>
            </label>
          </div>

          <label className={labelCls}>
            <span className={eyebrow}>Company name (optional)</span>
            <input className={inputCls} placeholder="e.g. Reliance Industries" value={name} onChange={e => setName(e.target.value)} />
          </label>

          <div className="grid grid-cols-2 gap-3">
            <label className={labelCls}>
              <span className={eyebrow}>Quantity *</span>
              <input type="number" min="1" step="1" className={inputCls} placeholder="e.g. 10" value={quantity} onChange={e => setQuantity(e.target.value)} required />
            </label>
            <label className={labelCls}>
              <span className={eyebrow}>Avg purchase price ₹ *</span>
              <input type="number" min="0.01" step="0.01" className={inputCls} placeholder="e.g. 2500.00" value={entryPrice} onChange={e => setEntryPrice(e.target.value)} required />
            </label>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <label className={labelCls}>
              <span className={eyebrow}>Stop-loss ₹ (optional)</span>
              <input type="number" min="0.01" step="0.01" className={inputCls} placeholder="e.g. 2300" value={stopLoss} onChange={e => setStopLoss(e.target.value)} />
            </label>
            <label className={labelCls}>
              <span className={eyebrow}>Target 1 ₹ (optional)</span>
              <input type="number" min="0.01" step="0.01" className={inputCls} placeholder="e.g. 2800" value={target1} onChange={e => setTarget1(e.target.value)} />
            </label>
          </div>

          <label className={labelCls}>
            <span className={eyebrow}>Target 2 ₹ (optional)</span>
            <input type="number" min="0.01" step="0.01" className={inputCls} placeholder="e.g. 3000" value={target2} onChange={e => setTarget2(e.target.value)} />
          </label>

          <label className={labelCls}>
            <span className={eyebrow}>Strategy / Setup</span>
            <input className={inputCls} placeholder="e.g. Breakout, Pullback" value={setupType} onChange={e => setSetupType(e.target.value)} />
          </label>

          <label className={labelCls}>
            <span className={eyebrow}>Thesis / Notes</span>
            <textarea className={inputCls + ' resize-none'} rows={2} placeholder="Why did you buy this?" value={thesis} onChange={e => setThesis(e.target.value)} />
          </label>

          <label className={labelCls}>
            <span className={eyebrow}>Additional notes</span>
            <input className={inputCls} placeholder="Any other notes" value={notes} onChange={e => setNotes(e.target.value)} />
          </label>

          {/* Cash accounting option */}
          <div className="rounded-md border border-caution/30 bg-caution/5 p-3">
            <label className="flex items-start gap-2 cursor-pointer">
              <input type="checkbox" className="mt-0.5 accent-accent" checked={cashBypass} onChange={e => setCashBypass(e.target.checked)} />
              <span className="text-xs text-content-muted">
                <strong className="text-content">This is an existing holding</strong> — I already have this stock and my starting balance reflects this purchase. Do not deduct cash again.
              </span>
            </label>
          </div>

          {flash && <p className="rounded-md bg-bull/10 px-3 py-2 text-xs text-bull">{flash}</p>}
          {err && <p className="rounded-md bg-bear/10 px-3 py-2 text-xs text-bear">{err}</p>}

          <div className="flex gap-2">
            <Button type="button" variant="default" className="flex-1" onClick={() => { reset(); onClose() }}>Cancel</Button>
            <Button type="submit" className="flex-1" disabled={busy}>{busy ? 'Saving…' : 'Add Holding'}</Button>
          </div>
        </form>
      </div>
    </div>
  )
}
