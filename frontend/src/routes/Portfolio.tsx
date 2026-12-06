import { useCallback, useEffect, useState, type FormEvent, type ReactNode } from 'react'
import { ArrowLeft, Plus, RefreshCw, Wallet } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { TabBar } from '@/components/ui/tabs'
import { EmptyState } from '@/components/states/empty-state'
import { ErrorState } from '@/components/states/error-state'
import { LoadingState } from '@/components/states/loading-state'
import { CapitalCards } from '@/components/portfolio/CapitalCards'
import { LedgerTable } from '@/components/portfolio/LedgerTable'
import { PerformancePanel } from '@/components/portfolio/PerformancePanel'
import { PositionsTable } from '@/components/portfolio/PositionsTable'
import { api, ApiError } from '@/lib/api'
import { cn } from '@/lib/utils'
import { pnlTone, rupees, signedRupees } from '@/lib/money'
import type {
  EquityPoint,
  LedgerPage,
  Overview,
  Position,
  PositionDetail,
  Reconciliation,
} from '@/types/portfolio'

const TABS = ['Overview', 'Open positions', 'Closed trades', 'Capital & ledger', 'Performance'] as const
type Tab = (typeof TABS)[number]
const TAB_ITEMS = TABS.map((t) => ({ id: t, label: t }))

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="block">
      <span className="label-eyebrow">{label}</span>
      {children}
    </label>
  )
}

const inputCls =
  'mt-0.5 w-full rounded-md border border-line bg-surface px-2 py-1.5 text-sm text-content focus:border-accent focus:outline-none'

export default function Portfolio() {
  const [tab, setTab] = useState<Tab>('Overview')
  const [overview, setOverview] = useState<Overview | null>(null)
  const [closed, setClosed] = useState<Position[] | null>(null)
  const [ledger, setLedger] = useState<LedgerPage | null>(null)
  const [equity, setEquity] = useState<EquityPoint[]>([])
  const [recon, setRecon] = useState<Reconciliation | null>(null)
  const [detail, setDetail] = useState<PositionDetail | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [flash, setFlash] = useState<string | null>(null)

  const refresh = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const [ov, cl, led, eq, rc] = await Promise.all([
        api.portfolioOverview(),
        api.closedTrades(),
        api.portfolioLedger(),
        api.equityHistory(),
        api.reconcile(),
      ])
      setOverview(ov)
      setClosed(cl.trades)
      setLedger(led)
      setEquity(eq)
      setRecon(rc)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to load the portfolio.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void refresh()
  }, [refresh])

  const act = useCallback(
    async (fn: () => Promise<unknown>, message: string) => {
      setBusy(true)
      setFlash(null)
      try {
        await fn()
        setFlash(message)
        await refresh()
      } catch (err) {
        setFlash(err instanceof ApiError ? err.message : 'Action failed.')
      } finally {
        setBusy(false)
      }
    },
    [refresh],
  )

  const openDetail = useCallback(async (id: number) => {
    setBusy(true)
    try {
      setDetail(await api.positionDetail(id))
    } catch (err) {
      setFlash(err instanceof ApiError ? err.message : 'Failed to open the position.')
    } finally {
      setBusy(false)
    }
  }, [])

  if (loading) return <LoadingState message="Loading your portfolio" />
  if (error) return <ErrorState detail={error} onRetry={() => void refresh()} />
  if (!overview) return <EmptyState title="No portfolio yet" description="Record a deposit to begin." />

  if (detail) {
    return <PositionDetailView detail={detail} busy={busy} onBack={() => { setDetail(null); void refresh() }}
      onAction={act} reopen={() => detail.position.position_id && openDetail(detail.position.position_id)} />
  }

  return (
    <div className="space-y-4">
      <header className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Wallet className="h-5 w-5 text-accent-deep" aria-hidden />
          <div>
            <h1 className="text-lg font-semibold text-content">Portfolio</h1>
            <p className="text-2xs text-content-faint">
              {overview.persistence_available
                ? 'Positions, capital, P&L and trade lifecycle.'
                : 'In-memory session (no database): state resets when the backend restarts.'}
            </p>
          </div>
        </div>
        <Button variant="outline" size="sm" onClick={() => void refresh()} disabled={busy}>
          <RefreshCw className={cn('mr-1 h-3.5 w-3.5', busy && 'animate-spin')} /> Refresh
        </Button>
      </header>

      {flash ? (
        <div className="rounded-md border border-accent/30 bg-accent-soft/40 px-3 py-1.5 text-2xs text-accent-deep">
          {flash}
        </div>
      ) : null}
      {recon && !recon.ok ? (
        <div className="rounded-md border border-bear/40 bg-bear/5 px-3 py-2 text-2xs text-bear">
          Reconciliation found {recon.discrepancies.length} issue(s): {recon.discrepancies.map((d) => d.detail).join(' ')}
        </div>
      ) : null}

      <TabBar tabs={TAB_ITEMS} active={tab} onChange={setTab} ariaLabel="Portfolio sections" />

      {tab === 'Overview' ? (
        <div className="space-y-4">
          <CapitalCards account={overview.account} />
          <Card>
            <CardHeader className="flex-row items-center justify-between">
              <CardTitle className="text-sm">Open positions ({overview.open_count})</CardTitle>
            </CardHeader>
            <CardContent>
              {overview.open_positions.length ? (
                <PositionsTable positions={overview.open_positions} onSelect={openDetail} />
              ) : (
                <p className="text-sm text-content-muted">No open positions. Record a trade below.</p>
              )}
            </CardContent>
          </Card>
          <RecordTradeCard busy={busy} onAction={act} />
        </div>
      ) : null}

      {tab === 'Open positions' ? (
        <Card>
          <CardContent className="pt-4">
            {overview.open_positions.length ? (
              <PositionsTable positions={overview.open_positions} onSelect={openDetail} />
            ) : (
              <p className="text-sm text-content-muted">No open positions.</p>
            )}
          </CardContent>
        </Card>
      ) : null}

      {tab === 'Closed trades' ? (
        <Card>
          <CardContent className="pt-4">
            {closed && closed.length ? (
              <PositionsTable positions={closed} closed onSelect={openDetail} />
            ) : (
              <p className="text-sm text-content-muted">No closed trades yet.</p>
            )}
          </CardContent>
        </Card>
      ) : null}

      {tab === 'Capital & ledger' ? (
        <div className="space-y-4">
          <CapitalCards account={overview.account} />
          <CashForms busy={busy} onAction={act} />
          <Card>
            <CardHeader><CardTitle className="text-sm">Transaction ledger</CardTitle></CardHeader>
            <CardContent>{ledger ? <LedgerTable entries={ledger.entries} /> : null}</CardContent>
          </Card>
          {recon ? (
            <Card>
              <CardHeader><CardTitle className="text-sm">Reconciliation</CardTitle></CardHeader>
              <CardContent className="space-y-1 text-xs">
                <div className="flex items-center gap-2">
                  <Badge variant="outline" className={recon.ok ? 'border-bull/40 text-bull' : 'border-bear/40 text-bear'}>
                    {recon.ok ? 'Balanced' : 'Discrepancy'}
                  </Badge>
                  <span className="text-content-muted">
                    ledger cash {rupees(recon.ledger_cash)} vs implied {rupees(recon.implied_cash)}
                  </span>
                </div>
                <p className="text-2xs text-content-faint">Checks: {recon.checks_run.join(', ')}.</p>
              </CardContent>
            </Card>
          ) : null}
        </div>
      ) : null}

      {tab === 'Performance' ? (
        <Card>
          <CardContent className="pt-4">
            <PerformancePanel perf={overview.performance} equity={equity} />
            <div className="mt-3">
              <Button variant="outline" size="sm" disabled={busy}
                onClick={() => void act(() => api.snapshot(), 'Equity snapshot recorded.')}>
                Record equity snapshot
              </Button>
            </div>
          </CardContent>
        </Card>
      ) : null}
    </div>
  )
}

function CashForms({ busy, onAction }: { busy: boolean; onAction: (fn: () => Promise<unknown>, m: string) => void }) {
  const [amount, setAmount] = useState('')
  return (
    <Card>
      <CardHeader><CardTitle className="text-sm">Deposit / withdraw</CardTitle></CardHeader>
      <CardContent className="flex flex-wrap items-end gap-2">
        <Field label="Amount (₹)">
          <input className={inputCls} value={amount} onChange={(e) => setAmount(e.target.value)}
            type="number" min="0" step="0.01" />
        </Field>
        <Button size="sm" disabled={busy || !amount}
          onClick={() => onAction(() => api.deposit(Number(amount)), 'Deposit recorded.')}>
          Deposit
        </Button>
        <Button size="sm" variant="outline" disabled={busy || !amount}
          onClick={() => onAction(() => api.withdraw(Number(amount)), 'Withdrawal recorded.')}>
          Withdraw
        </Button>
      </CardContent>
    </Card>
  )
}

function RecordTradeCard({ busy, onAction }: { busy: boolean; onAction: (fn: () => Promise<unknown>, m: string) => void }) {
  const [form, setForm] = useState({ symbol: '', quantity: '', entry_price: '', stop_loss: '', target1: '', sector: '' })
  const set = (k: string, v: string) => setForm((f) => ({ ...f, [k]: v }))
  const submit = (e: FormEvent) => {
    e.preventDefault()
    onAction(
      () => api.openManual({
        symbol: form.symbol.trim().toUpperCase(),
        quantity: Number(form.quantity),
        entry_price: Number(form.entry_price),
        stop_loss: form.stop_loss ? Number(form.stop_loss) : undefined,
        target1: form.target1 ? Number(form.target1) : undefined,
        sector: form.sector || undefined,
      }),
      'Trade recorded.',
    )
    setForm({ symbol: '', quantity: '', entry_price: '', stop_loss: '', target1: '', sector: '' })
  }
  return (
    <Card>
      <CardHeader className="flex-row items-center gap-2">
        <Plus className="h-4 w-4 text-accent-deep" aria-hidden />
        <CardTitle className="text-sm">Record a trade you made</CardTitle>
      </CardHeader>
      <CardContent>
        <form onSubmit={submit} className="grid grid-cols-2 gap-2 lg:grid-cols-3">
          <Field label="Symbol"><input className={inputCls} value={form.symbol} onChange={(e) => set('symbol', e.target.value)} required /></Field>
          <Field label="Quantity"><input className={inputCls} type="number" min="1" value={form.quantity} onChange={(e) => set('quantity', e.target.value)} required /></Field>
          <Field label="Entry price"><input className={inputCls} type="number" min="0" step="0.01" value={form.entry_price} onChange={(e) => set('entry_price', e.target.value)} required /></Field>
          <Field label="Stop-loss"><input className={inputCls} type="number" min="0" step="0.01" value={form.stop_loss} onChange={(e) => set('stop_loss', e.target.value)} /></Field>
          <Field label="Target 1"><input className={inputCls} type="number" min="0" step="0.01" value={form.target1} onChange={(e) => set('target1', e.target.value)} /></Field>
          <Field label="Sector"><input className={inputCls} value={form.sector} onChange={(e) => set('sector', e.target.value)} /></Field>
          <div className="col-span-2 lg:col-span-3">
            <Button type="submit" size="sm" disabled={busy}>Record trade</Button>
            <span className="ml-2 text-2xs text-content-faint">Records a trade you already entered; the risk engine’s opinion is shown as information.</span>
          </div>
        </form>
      </CardContent>
    </Card>
  )
}

function PositionDetailView({
  detail, busy, onBack, onAction, reopen,
}: {
  detail: PositionDetail
  busy: boolean
  onBack: () => void
  onAction: (fn: () => Promise<unknown>, m: string) => void
  reopen: () => void
}) {
  const p = detail.position
  const [exitQty, setExitQty] = useState('')
  const [exitPrice, setExitPrice] = useState('')
  const [newStop, setNewStop] = useState('')
  const id = p.position_id as number
  return (
    <div className="space-y-4">
      <Button variant="outline" size="sm" onClick={onBack}><ArrowLeft className="mr-1 h-3.5 w-3.5" /> Back</Button>
      <Card>
        <CardHeader className="flex-row items-center justify-between">
          <CardTitle className="text-base">{p.symbol} · {p.name ?? ''}</CardTitle>
          <Badge variant="outline">{p.status.replace(/_/g, ' ').toLowerCase()}</Badge>
        </CardHeader>
        <CardContent className="grid gap-2 grid-cols-2 lg:grid-cols-4 text-xs">
          <div><div className="label-eyebrow">Remaining</div><div className="tabular">{p.remaining_quantity} / {p.total_bought}</div></div>
          <div><div className="label-eyebrow">Avg entry</div><div className="tabular">{rupees(p.average_entry_price, 2)}</div></div>
          <div><div className="label-eyebrow">Mark</div><div className="tabular">{p.current_price === null ? '— n/a' : rupees(p.current_price, 2)}</div></div>
          <div><div className="label-eyebrow">Unrealized</div><div className={cn('tabular', pnlTone(p.unrealized_pnl))}>{p.unrealized_pnl === null ? '—' : signedRupees(p.unrealized_pnl)}</div></div>
          <div><div className="label-eyebrow">Realized</div><div className={cn('tabular', pnlTone(p.realized_pnl))}>{signedRupees(p.realized_pnl)}</div></div>
          <div><div className="label-eyebrow">Stop</div><div className="tabular">{rupees(p.stop_loss, 2)}</div></div>
          <div><div className="label-eyebrow">Current risk</div><div className="tabular">{rupees(p.total_remaining_risk)}</div></div>
          <div><div className="label-eyebrow">Holding</div><div className="tabular">{p.holding_days ?? '—'} d</div></div>
        </CardContent>
      </Card>

      {p.status !== 'CLOSED' && p.remaining_quantity > 0 ? (
        <Card>
          <CardHeader><CardTitle className="text-sm">Manage</CardTitle></CardHeader>
          <CardContent className="flex flex-wrap items-end gap-2">
            <Field label="Exit qty"><input className={inputCls} type="number" min="1" max={p.remaining_quantity} value={exitQty} onChange={(e) => setExitQty(e.target.value)} /></Field>
            <Field label="Exit price"><input className={inputCls} type="number" min="0" step="0.01" value={exitPrice} onChange={(e) => setExitPrice(e.target.value)} /></Field>
            <Button size="sm" disabled={busy || !exitQty || !exitPrice}
              onClick={() => onAction(() => api.exitPosition(id, { quantity: Number(exitQty), exit_price: Number(exitPrice) }).then(reopen), 'Exit recorded.')}>
              Record exit
            </Button>
            <Field label="New stop"><input className={inputCls} type="number" min="0" step="0.01" value={newStop} onChange={(e) => setNewStop(e.target.value)} /></Field>
            <Button size="sm" variant="outline" disabled={busy || !newStop}
              onClick={() => onAction(() => api.updateStop(id, Number(newStop)).then(reopen), 'Stop updated.')}>
              Update stop
            </Button>
            <Button size="sm" variant="outline" disabled={busy}
              onClick={() => onAction(() => api.stopToBreakeven(id).then(reopen), 'Stop moved to breakeven.')}>
              Stop → breakeven
            </Button>
          </CardContent>
        </Card>
      ) : null}

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader><CardTitle className="text-sm">Lifecycle & stop history</CardTitle></CardHeader>
          <CardContent className="space-y-1 text-2xs">
            {detail.events.map((e, i) => (
              <div key={i} className="text-content-muted">{e.at.slice(0, 10)} · {e.previous} → {e.new} ({e.reason})</div>
            ))}
            {detail.stop_history.map((s, i) => (
              <div key={`s${i}`} className="text-content-faint">stop {s.previous_level ?? '—'} → {s.new_level} ({s.reason})</div>
            ))}
            {!detail.events.length && !detail.stop_history.length ? <p className="text-content-faint">No history yet.</p> : null}
          </CardContent>
        </Card>
        <JournalCard detail={detail} busy={busy} onAction={onAction} reopen={reopen} />
      </div>
    </div>
  )
}

function JournalCard({
  detail, busy, onAction, reopen,
}: {
  detail: PositionDetail
  busy: boolean
  onAction: (fn: () => Promise<unknown>, m: string) => void
  reopen: () => void
}) {
  const id = detail.position.position_id as number
  const [j, setJ] = useState(detail.journal)
  const set = (k: string, v: string) => setJ((prev) => ({ ...prev, [k]: v }))
  return (
    <Card>
      <CardHeader><CardTitle className="text-sm">Trade journal</CardTitle></CardHeader>
      <CardContent className="space-y-2">
        <Field label="Thesis"><textarea className={inputCls} rows={2} value={j.thesis} onChange={(e) => set('thesis', e.target.value)} /></Field>
        <Field label="Mistakes"><textarea className={inputCls} rows={2} value={j.mistakes} onChange={(e) => set('mistakes', e.target.value)} /></Field>
        <Field label="Lessons"><textarea className={inputCls} rows={2} value={j.lessons} onChange={(e) => set('lessons', e.target.value)} /></Field>
        <Button size="sm" disabled={busy}
          onClick={() => onAction(() => api.updateJournal(id, {
            thesis: j.thesis, mistakes: j.mistakes, lessons: j.lessons,
          }).then(reopen), 'Journal saved.')}>
          Save journal
        </Button>
      </CardContent>
    </Card>
  )
}
