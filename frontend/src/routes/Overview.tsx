/**
 * Personal Trading Home — the main dashboard.
 * Data is live from Phase 8 portfolio APIs — no sample data, no hardcoded prices.
 */
import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Wallet,
  TrendingUp,
  TrendingDown,
  BarChart2,
  Plus,
  RefreshCw,
  AlertCircle,
  ArrowUpRight,
  ArrowDownRight,
  DollarSign,
  Activity,
} from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { MarketSnapshotCard } from '@/components/overview/MarketSnapshotCard'
import { HoldingsTable } from '@/components/account/HoldingsTable'
import { AddHoldingModal } from '@/components/account/AddHoldingModal'
import { ManageFundsModal } from '@/components/account/ManageFundsModal'
import { FirstTimeSetup } from '@/components/account/FirstTimeSetup'
import { api } from '@/lib/api'
import { rupees, signedRupees, pct, pnlTone } from '@/lib/money'
import { cn } from '@/lib/utils'
import type { CapitalSummary, Position, Overview, Performance } from '@/types/portfolio'

/* ── stat card ─────────────────────────────────────────────────────── */
function StatCard({
  label,
  value,
  sub,
  bull,
  bear,
  icon: Icon,
}: {
  label: string
  value: string
  sub?: string
  bull?: boolean
  bear?: boolean
  icon?: React.ComponentType<{ className?: string }>
}) {
  return (
    <div
      className={cn(
        'group relative rounded-xl border bg-surface p-5 space-y-2 transition-all duration-200',
        'hover:-translate-y-0.5 hover:shadow-md hover:shadow-black/5',
        bull
          ? 'border-bull/20 hover:border-bull/40'
          : bear
          ? 'border-bear/20 hover:border-bear/40'
          : 'border-line hover:border-accent/30',
      )}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="label-eyebrow text-content-faint">{label}</span>
        {Icon && (
          <span
            className={cn(
              'rounded-lg p-1.5 transition-colors duration-200',
              bull
                ? 'bg-bull/10 text-bull group-hover:bg-bull/15'
                : bear
                ? 'bg-bear/10 text-bear group-hover:bg-bear/15'
                : 'bg-accent-soft text-accent group-hover:bg-accent-soft/80',
            )}
          >
            <Icon className="h-3.5 w-3.5" />
          </span>
        )}
      </div>
      <div
        className={cn(
          'text-2xl font-bold tabular-nums tracking-tight',
          bull && 'text-bull',
          bear && 'text-bear',
          !bull && !bear && 'text-content',
        )}
      >
        {value}
      </div>
      {sub && <div className="text-xs text-content-faint">{sub}</div>}
    </div>
  )
}

/* ── main page ───────────────────────────────────────────────────────── */
export default function Overview() {
  const navigate = useNavigate()

  const [capital, setCapital] = useState<CapitalSummary | null>(null)
  const [overview, setOverview] = useState<Overview | null>(null)
  const [positions, setPositions] = useState<Position[]>([])
  const [loading, setLoading] = useState(true)
  const [err, setErr] = useState<string | null>(null)
  const [refreshing, setRefreshing] = useState(false)

  const [showAdd, setShowAdd] = useState(false)
  const [showFunds, setShowFunds] = useState(false)
  const [addMorePos, setAddMorePos] = useState<Position | null>(null)

  const load = useCallback(async (silent = false) => {
    if (!silent) setLoading(true)
    else setRefreshing(true)
    setErr(null)
    try {
      const [cap, ov, pos] = await Promise.all([
        api.portfolioCapital(),
        api.portfolioOverview(),
        api.openPositions(),
      ])
      setCapital(cap)
      setOverview(ov)
      setPositions(pos)
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : 'Failed to load account data')
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }, [])

  useEffect(() => { void load() }, [load])

  /* ── first-time setup ─────────────────────────────────────────────── */
  const needsSetup =
    !loading &&
    !err &&
    capital &&
    capital.deposits === 0 &&
    positions.length === 0

  if (needsSetup) {
    return <FirstTimeSetup onDone={() => void load()} />
  }

  /* ── loading skeleton ─────────────────────────────────────────────── */
  if (loading) {
    return (
      <div className="mx-auto max-w-6xl space-y-6 animate-pulse">
        <div className="h-24 rounded-xl bg-surface border border-line" />
        <div className="grid gap-4 grid-cols-2 sm:grid-cols-4">
          {Array.from({ length: 8 }).map((_, i) => (
            <div key={i} className="h-28 rounded-xl bg-surface border border-line" />
          ))}
        </div>
        <div className="h-56 rounded-xl bg-surface border border-line" />
      </div>
    )
  }

  if (err) {
    return (
      <div className="flex flex-col items-center justify-center gap-4 py-20 text-center">
        <AlertCircle className="h-10 w-10 text-bear" />
        <p className="text-sm text-content-muted">{err}</p>
        <Button variant="default" size="sm" onClick={() => void load()}>
          Retry
        </Button>
      </div>
    )
  }

  /* ── derived values ───────────────────────────────────────────────── */
  const cash = capital?.available_cash ?? 0
  const invested = capital?.invested_capital ?? 0
  const totalEquity = capital?.total_equity ?? null
  const unrealisedPnl = capital?.unrealized_pnl ?? null
  const realisedPnl = capital?.realized_pnl ?? 0
  const deposits = capital?.deposits ?? 0
  const withdrawals = capital?.withdrawals ?? 0

  const perf: Performance | null = overview?.performance ?? null
  const openCount = overview?.open_count ?? positions.length

  /* portfolio return: (net equity - net_contributed) / net_contributed */
  const netContrib = capital?.net_contributed ?? 0
  const portReturn =
    totalEquity !== null && netContrib > 0
      ? ((totalEquity - netContrib) / netContrib) * 100
      : null

  return (
    <div className="mx-auto max-w-6xl space-y-8 pb-12">

      {/* ── Account header ─────────────────────────────────────────────── */}
      <header className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-line/60 bg-gradient-to-br from-accent-soft/70 via-surface to-surface px-6 py-5 shadow-sm">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-content">My Account</h1>
          <p className="mt-1 text-sm text-content-muted">
            All numbers from your ledger — no estimates, no sample data.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <Button
            variant="default"
            size="sm"
            onClick={() => setShowFunds(true)}
            className="gap-2 px-4"
          >
            <Wallet className="h-3.5 w-3.5" />
            Manage Funds
          </Button>
          <Button
            size="sm"
            onClick={() => setShowAdd(true)}
            className="gap-2 px-4"
          >
            <Plus className="h-3.5 w-3.5" />
            Add Holding
          </Button>
          <button
            onClick={() => void load(true)}
            disabled={refreshing}
            className="rounded-lg border border-line bg-surface p-2 text-content-muted shadow-sm transition-all hover:border-accent/40 hover:bg-accent-soft/50 hover:text-accent disabled:opacity-50"
            title="Refresh data"
          >
            <RefreshCw className={cn('h-4 w-4', refreshing && 'animate-spin')} />
          </button>
        </div>
      </header>

      {/* ── Account overview cards ──────────────────────────────────────── */}
      <section>
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-xs font-semibold uppercase tracking-widest text-content-faint">
            Account Overview
          </h2>
        </div>
        <div className="grid gap-4 grid-cols-2 sm:grid-cols-4">
          <StatCard
            label="Total Equity"
            value={totalEquity !== null ? rupees(totalEquity) : '—'}
            icon={BarChart2}
          />
          <StatCard
            label="Available Cash"
            value={rupees(cash)}
            icon={DollarSign}
          />
          <StatCard
            label="Invested Capital"
            value={rupees(invested)}
            icon={Activity}
          />
          <StatCard
            label="Unrealised P&L"
            value={unrealisedPnl !== null ? signedRupees(unrealisedPnl) : '—'}
            bull={unrealisedPnl !== null && unrealisedPnl > 0}
            bear={unrealisedPnl !== null && unrealisedPnl < 0}
            icon={unrealisedPnl !== null && unrealisedPnl >= 0 ? ArrowUpRight : ArrowDownRight}
          />
          <StatCard
            label="Realised P&L"
            value={signedRupees(realisedPnl)}
            bull={realisedPnl > 0}
            bear={realisedPnl < 0}
            icon={realisedPnl >= 0 ? TrendingUp : TrendingDown}
          />
          <StatCard
            label="Portfolio Return"
            value={portReturn !== null ? pct(portReturn) : '—'}
            bull={portReturn !== null && portReturn > 0}
            bear={portReturn !== null && portReturn < 0}
            icon={portReturn !== null && portReturn >= 0 ? ArrowUpRight : ArrowDownRight}
          />
          <StatCard
            label="Open Positions"
            value={String(openCount)}
            icon={BarChart2}
          />
          <StatCard
            label="Total Deposited"
            value={rupees(deposits)}
            icon={Wallet}
          />
        </div>
        {withdrawals > 0 && (
          <p className="mt-2 text-xs text-content-faint">
            Total withdrawn: {rupees(withdrawals)}
          </p>
        )}
      </section>

      {/* ── My Holdings ────────────────────────────────────────────────── */}
      <section>
        <div className="mb-4 flex items-center justify-between">
          <div>
            <h2 className="text-base font-semibold text-content">My Holdings</h2>
            <p className="mt-0.5 text-xs text-content-muted">
              {openCount > 0
                ? `${openCount} open position${openCount === 1 ? '' : 's'} · click ✏ on any row to edit stop / targets inline`
                : 'No open positions yet'}
            </p>
          </div>
          <Button
            size="sm"
            variant="default"
            onClick={() => setShowAdd(true)}
            className="gap-2 px-4"
          >
            <Plus className="h-3.5 w-3.5" />
            Add Holding
          </Button>
        </div>

        {positions.length === 0 ? (
          <div className="rounded-xl border border-dashed border-line bg-surface/50 py-16 text-center">
            <TrendingUp className="mx-auto mb-3 h-9 w-9 text-content-faint" />
            <p className="text-sm font-medium text-content-muted">No open positions.</p>
            <p className="mt-1 text-xs text-content-faint">
              Add an existing holding or open a new trade.
            </p>
            <Button size="sm" onClick={() => setShowAdd(true)} className="mt-5 gap-2">
              <Plus className="h-3.5 w-3.5" />
              Add my first holding
            </Button>
          </div>
        ) : (
          <div className="rounded-xl border border-line bg-surface shadow-sm overflow-hidden">
            <HoldingsTable
              positions={positions}
              onRefresh={() => void load(true)}
              onAddMore={(p) => { setAddMorePos(p); setShowAdd(true) }}
            />
          </div>
        )}
      </section>

      {/* ── Portfolio Performance ────────────────────────────────────── */}
      {perf && perf.has_history && (
        <section>
          <h2 className="text-xs font-semibold uppercase tracking-widest text-content-faint mb-4">
            Portfolio Performance
          </h2>
          <div className="grid gap-4 sm:grid-cols-3">
            <Card className="border-line shadow-sm hover:shadow-md transition-shadow duration-200">
              <CardHeader className="pb-2">
                <CardTitle className="text-xs font-semibold uppercase tracking-wide text-content-faint">Win / Loss</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="flex gap-6 text-sm">
                  <div>
                    <span className="label-eyebrow block mb-0.5">Wins</span>
                    <span className={cn('text-2xl font-bold tabular-nums', pnlTone(1))}>
                      {perf.winning_trades}
                    </span>
                  </div>
                  <div>
                    <span className="label-eyebrow block mb-0.5">Losses</span>
                    <span className={cn('text-2xl font-bold tabular-nums', pnlTone(-1))}>
                      {perf.losing_trades}
                    </span>
                  </div>
                  {perf.win_rate_pct !== null && (
                    <div>
                      <span className="label-eyebrow block mb-0.5">Win rate</span>
                      <span className="text-2xl font-bold tabular-nums text-content">
                        {pct(perf.win_rate_pct)}
                      </span>
                    </div>
                  )}
                </div>
              </CardContent>
            </Card>

            <Card className="border-line shadow-sm hover:shadow-md transition-shadow duration-200">
              <CardHeader className="pb-2">
                <CardTitle className="text-xs font-semibold uppercase tracking-wide text-content-faint">Avg Trade</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2.5">
                {perf.average_win !== null && (
                  <div className="flex justify-between items-center">
                    <span className="text-xs text-content-muted">Avg winner</span>
                    <span className={cn('text-sm font-semibold tabular-nums', pnlTone(1))}>{signedRupees(perf.average_win)}</span>
                  </div>
                )}
                {perf.average_loss !== null && (
                  <div className="flex justify-between items-center">
                    <span className="text-xs text-content-muted">Avg loser</span>
                    <span className={cn('text-sm font-semibold tabular-nums', pnlTone(-1))}>{signedRupees(perf.average_loss)}</span>
                  </div>
                )}
                {perf.profit_factor !== null && (
                  <div className="flex justify-between items-center">
                    <span className="text-xs text-content-muted">Profit factor</span>
                    <span className="text-sm font-bold text-content tabular-nums">{perf.profit_factor.toFixed(2)}</span>
                  </div>
                )}
              </CardContent>
            </Card>

            <Card className="border-line shadow-sm hover:shadow-md transition-shadow duration-200">
              <CardHeader className="pb-2">
                <CardTitle className="text-xs font-semibold uppercase tracking-wide text-content-faint">Exposure</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2.5">
                <div className="flex justify-between items-center">
                  <span className="text-xs text-content-muted">Market value</span>
                  <span className="text-sm font-semibold text-content tabular-nums">{rupees(capital?.open_market_value ?? 0)}</span>
                </div>
                <div className="flex justify-between items-center">
                  <span className="text-xs text-content-muted">Invested</span>
                  <span className="text-sm font-semibold text-content tabular-nums">{rupees(invested)}</span>
                </div>
                <div className="flex justify-between items-center">
                  <span className="text-xs text-content-muted">Cash</span>
                  <span className="text-sm font-semibold text-content tabular-nums">{rupees(cash)}</span>
                </div>
              </CardContent>
            </Card>
          </div>
        </section>
      )}

      {/* ── Market Snapshot ─────────────────────────────────────────── */}
      <section>
        <h2 className="text-xs font-semibold uppercase tracking-widest text-content-faint mb-4">
          Market Overview
        </h2>
        <MarketSnapshotCard />
      </section>

      {/* ── SwingPilot Intelligence ─────────────────────────────────── */}
      <section>
        <h2 className="text-xs font-semibold uppercase tracking-widest text-content-faint mb-4">
          SwingPilot Intelligence
        </h2>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[
            { label: 'Stock Scanner', desc: 'Find breakout setups from NIFTY, MIDCAP, SMALLCAP indices', path: '/scanner', phase: 3, available: false },
            { label: 'AI Validation', desc: 'Deep research & thesis validation for any setup', path: '/research', phase: 4, available: false },
            { label: 'Risk Calculator', desc: 'Position sizing, risk-reward, stop placement', path: '/risk', phase: 7, available: false },
            { label: 'Full Portfolio', desc: 'Detailed positions, closed trades, ledger, performance', path: '/portfolio', phase: 8, available: true },
            { label: 'Strategy Lab', desc: 'Manage trade plans and swing strategies', path: '/strategies', phase: 5, available: false },
            { label: 'AI Agent', desc: 'Autonomous orchestration across all modules', path: '/agent', phase: 9, available: false },
          ].map((m) => (
            <button
              key={m.path}
              onClick={() => { if (m.available) navigate(m.path) }}
              className={cn(
                'group rounded-xl border bg-surface p-5 text-left transition-all duration-200',
                m.available
                  ? 'border-line/60 hover:border-accent/40 hover:-translate-y-0.5 hover:shadow-md hover:shadow-black/5 cursor-pointer'
                  : 'border-line/40 opacity-55 cursor-not-allowed',
              )}
            >
              <div className="flex items-start justify-between gap-3">
                <span className="text-sm font-semibold text-content">{m.label}</span>
                {m.available ? (
                  <Badge variant="accent" className="text-2xs shrink-0">Live</Badge>
                ) : (
                  <Badge variant="neutral" className="text-2xs shrink-0">Phase {m.phase}</Badge>
                )}
              </div>
              <p className="mt-2 text-xs leading-relaxed text-content-muted">{m.desc}</p>
              {m.available && (
                <div className="mt-3 flex items-center gap-1 text-2xs font-medium text-accent opacity-0 transition-opacity duration-150 group-hover:opacity-100">
                  Open <ArrowUpRight className="h-3 w-3" />
                </div>
              )}
            </button>
          ))}
        </div>
      </section>

      {/* ── Modals ─────────────────────────────────────────────────── */}
      {showAdd && (
        <AddHoldingModal
          prefill={addMorePos ?? undefined}
          open={showAdd}
          onClose={() => { setShowAdd(false); setAddMorePos(null) }}
          onDone={() => { setShowAdd(false); setAddMorePos(null); void load(true) }}
        />
      )}
      {showFunds && (
        <ManageFundsModal
          open={showFunds}
          onClose={() => setShowFunds(false)}
          onDone={() => { setShowFunds(false); void load(true) }}
        />
      )}
    </div>
  )
}
