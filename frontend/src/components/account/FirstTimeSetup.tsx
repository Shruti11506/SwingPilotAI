/**
 * Shown when the account has no capital contributions and no positions.
 * Guides user to set their starting cash balance.
 */
import { useState } from 'react'
import { Wallet, TrendingUp } from 'lucide-react'
import { api, ApiError } from '@/lib/api'

export function FirstTimeSetup({ onDone }: { onDone: () => void }) {
  const [cash, setCash] = useState('')
  const [note, setNote] = useState('Opening balance')
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)

  const submit = async () => {
    setErr(null)
    const amount = parseFloat(cash)
    if (isNaN(amount) || amount < 0) { setErr('Enter a valid amount (0 or more)'); return }
    setBusy(true)
    try {
      await api.deposit(amount, note || 'Opening balance')
      onDone()
    } catch (ex) {
      setErr(ex instanceof ApiError ? ex.message : 'Setup failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="flex min-h-[60vh] items-center justify-center px-4">
      <div className="w-full max-w-md space-y-6 text-center">
        <div className="flex justify-center">
          <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-accent/10">
            <Wallet className="h-8 w-8 text-accent" />
          </div>
        </div>

        <div>
          <h1 className="text-2xl font-bold text-content">Set up your account</h1>
          <p className="mt-2 text-sm text-content-muted">
            Enter your starting cash balance. This becomes the single source of truth
            for your account — every deposit, withdrawal, and trade will adjust it.
          </p>
        </div>

        <div className="rounded-xl border border-line bg-surface p-6 text-left space-y-4">
          <label className="block">
            <span className="label-eyebrow mb-1 block">Starting cash balance (₹)</span>
            <input
              type="number"
              min="0"
              step="0.01"
              value={cash}
              onChange={e => setCash(e.target.value)}
              placeholder="e.g. 500000"
              autoFocus
              className="w-full rounded-lg border border-line bg-base px-4 py-3 text-lg font-medium text-content focus:border-accent focus:outline-none"
            />
            <p className="mt-1 text-xs text-content-faint">
              If you already hold stocks, enter only your uninvested cash here. You can
              add existing holdings in the next step.
            </p>
          </label>

          <label className="block">
            <span className="label-eyebrow mb-1 block">Note</span>
            <input
              type="text"
              value={note}
              onChange={e => setNote(e.target.value)}
              className="w-full rounded-lg border border-line bg-base px-3 py-2 text-sm text-content focus:border-accent focus:outline-none"
            />
          </label>
        </div>

        {err && <p className="rounded-lg bg-bear/10 px-4 py-3 text-sm text-bear text-left">{err}</p>}

        <button
          onClick={() => void submit()}
          disabled={busy || !cash}
          className="flex w-full items-center justify-center gap-2 rounded-lg bg-accent py-3 text-sm font-semibold text-white hover:bg-accent-deep disabled:opacity-50"
        >
          <TrendingUp className="h-4 w-4" />
          {busy ? 'Setting up…' : 'Set starting balance & continue'}
        </button>

        <p className="text-xs text-content-faint">
          You can adjust this later via Manage Funds in the account menu.
        </p>
      </div>
    </div>
  )
}
