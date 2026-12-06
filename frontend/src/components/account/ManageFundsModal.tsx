/**
 * Modal for deposits, withdrawals, and viewing recent ledger entries.
 * All data persisted via Phase 8 portfolio API.
 */
import { useState, useEffect, useCallback } from 'react'
import { X } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { rupees, signedRupees, pnlTone } from '@/lib/money'
import { api, ApiError } from '@/lib/api'
import { cn } from '@/lib/utils'
import type { CapitalSummary, LedgerPage } from '@/types/portfolio'

const inputCls = 'mt-0.5 w-full rounded-md border border-line bg-surface px-2 py-1.5 text-sm text-content focus:border-accent focus:outline-none'

export function ManageFundsModal({
  open,
  onClose,
  onDone,
}: {
  open: boolean
  onClose: () => void
  onDone?: () => void
}) {
  const [capital, setCapital] = useState<CapitalSummary | null>(null)
  const [ledger, setLedger] = useState<LedgerPage | null>(null)
  const [mode, setMode] = useState<'deposit' | 'withdraw'>('deposit')
  const [amount, setAmount] = useState('')
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [flash, setFlash] = useState<string | null>(null)
  const [err, setErr] = useState<string | null>(null)

  const load = useCallback(async () => {
    try {
      const [cap, led] = await Promise.all([api.portfolioCapital(), api.portfolioLedger(10, 0)])
      setCapital(cap)
      setLedger(led)
    } catch { /* silent */ }
  }, [])

  useEffect(() => { if (open) { void load(); setFlash(null); setErr(null); setAmount(''); setNote('') } }, [open, load])

  if (!open) return null

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    const val = parseFloat(amount)
    if (!val || val <= 0) { setErr('Enter a valid positive amount.'); return }
    setBusy(true); setErr(null); setFlash(null)
    try {
      if (mode === 'deposit') {
        await api.deposit(val, note)
        setFlash(`₹${val.toLocaleString('en-IN')} deposited.`)
      } else {
        await api.withdraw(val, note)
        setFlash(`₹${val.toLocaleString('en-IN')} withdrawn.`)
      }
      setAmount(''); setNote('')
      await load()
      onDone?.()
    } catch (ex) {
      setErr(ex instanceof ApiError ? ex.message : 'Transaction failed.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4" onClick={e => e.target === e.currentTarget && onClose()}>
      <div className="w-full max-w-sm rounded-xl border border-line bg-surface shadow-2xl">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-line px-4 py-3">
          <h2 className="text-sm font-semibold text-content">Manage Funds</h2>
          <button onClick={onClose} className="rounded p-1 text-content-muted hover:text-content"><X className="h-4 w-4" /></button>
        </div>

        {/* Balance */}
        {capital && (
          <div className="border-b border-line px-4 py-3">
            <div className="grid grid-cols-2 gap-2">
              <div>
                <p className="label-eyebrow">Available cash</p>
                <p className="text-lg font-semibold text-content">{rupees(capital.available_cash)}</p>
              </div>
              <div>
                <p className="label-eyebrow">Total equity</p>
                <p className="text-lg font-semibold text-content">{rupees(capital.total_equity ?? capital.available_cash + capital.invested_capital)}</p>
              </div>
              {capital.unrealized_pnl !== null && (
                <div>
                  <p className="label-eyebrow">Unrealized P&L</p>
                  <p className={cn('text-sm font-medium', pnlTone(capital.unrealized_pnl))}>{signedRupees(capital.unrealized_pnl)}</p>
                </div>
              )}
              <div>
                <p className="label-eyebrow">Realized P&L</p>
                <p className={cn('text-sm font-medium', pnlTone(capital.realized_pnl))}>{signedRupees(capital.realized_pnl)}</p>
              </div>
            </div>
          </div>
        )}

        {/* Form */}
        <form onSubmit={e => void submit(e)} className="space-y-3 px-4 py-3">
          <div className="flex gap-2">
            {(['deposit', 'withdraw'] as const).map(m => (
              <button key={m} type="button" onClick={() => setMode(m)}
                className={cn('tab-pill flex-1 py-1.5 text-xs', mode === m ? 'tab-pill-active' : 'border-line bg-surface text-content-muted hover:-translate-y-[1px] hover:border-accent/40 hover:bg-accent-soft hover:text-accent-deep hover:shadow-sm')}>
                {m === 'deposit' ? '+ Deposit' : '− Withdraw'}
              </button>
            ))}
          </div>
          <label className="block">
            <span className="label-eyebrow">Amount (₹)</span>
            <input type="number" min="1" step="0.01" className={inputCls} placeholder="e.g. 10000" value={amount} onChange={e => setAmount(e.target.value)} required />
          </label>
          <label className="block">
            <span className="label-eyebrow">Note (optional)</span>
            <input type="text" className={inputCls} placeholder="e.g. Monthly top-up" value={note} onChange={e => setNote(e.target.value)} />
          </label>
          {flash && <p className="rounded-md bg-bull/10 px-3 py-2 text-xs text-bull">{flash}</p>}
          {err && <p className="rounded-md bg-bear/10 px-3 py-2 text-xs text-bear">{err}</p>}
          <Button type="submit" className="w-full" disabled={busy}>{busy ? 'Saving…' : mode === 'deposit' ? 'Deposit' : 'Withdraw'}</Button>
        </form>

        {/* Recent entries */}
        {ledger && ledger.entries.length > 0 && (
          <div className="border-t border-line px-4 pb-4">
            <p className="label-eyebrow mb-2 mt-3">Recent transactions</p>
            <div className="space-y-1 max-h-32 overflow-y-auto">
              {ledger.entries.filter(e => ['DEPOSIT', 'WITHDRAWAL'].includes(e.kind)).slice(0, 5).map((e, i) => (
                <div key={i} className="flex items-center justify-between text-xs">
                  <span className="text-content-muted">{e.kind.toLowerCase()} {e.note ? `· ${e.note}` : ''}</span>
                  <span className={cn('font-medium tabular-nums', e.cash_delta >= 0 ? 'text-bull' : 'text-bear')}>{e.cash_delta >= 0 ? '+' : ''}{rupees(e.cash_delta)}</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
