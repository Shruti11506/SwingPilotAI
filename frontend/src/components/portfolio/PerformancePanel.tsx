import { cn } from '@/lib/utils'
import { pnlTone, rupees, signedRupees } from '@/lib/money'
import type { EquityPoint, Performance } from '@/types/portfolio'

function Stat({ label, value, tone }: { label: string; value: string; tone?: string }) {
  return (
    <div className="rounded-md border border-line bg-surface p-2.5">
      <div className="label-eyebrow truncate">{label}</div>
      <div className={cn('tabular mt-0.5 text-sm font-medium', tone ?? 'text-content')}>{value}</div>
    </div>
  )
}

/** Realized performance over closed trades, with an honest empty/low-confidence state. */
export function PerformancePanel({ perf, equity }: { perf: Performance; equity: EquityPoint[] }) {
  if (!perf.has_history) {
    return (
      <div className="rounded-md border border-dashed border-line p-6 text-center">
        <p className="text-sm text-content-muted">{perf.note || 'No closed trades yet.'}</p>
        <p className="mt-1 text-2xs text-content-faint">
          Win rate, profit factor and streaks appear once you have closed trades.
        </p>
      </div>
    )
  }
  return (
    <div className="space-y-3">
      {perf.low_confidence ? (
        <div className="rounded-md border border-caution/30 bg-caution/5 p-2 text-2xs text-caution">
          {perf.note}
        </div>
      ) : null}
      <div className="grid gap-2 grid-cols-2 lg:grid-cols-4">
        <Stat label="Closed trades" value={String(perf.closed_trades)} />
        <Stat label="Win rate" value={perf.win_rate_pct !== null ? `${perf.win_rate_pct.toFixed(0)}%` : '—'} />
        <Stat label="Profit factor" value={perf.profit_factor !== null ? perf.profit_factor.toFixed(2) : '— (no losses yet)'} />
        <Stat label="Realized P&L" value={signedRupees(perf.realized_pnl)} tone={pnlTone(perf.realized_pnl)} />
        <Stat label="Avg win" value={rupees(perf.average_win)} tone="text-bull" />
        <Stat label="Avg loss" value={rupees(perf.average_loss)} tone="text-bear" />
        <Stat label="Best / worst" value={`${signedRupees(perf.best_trade)} / ${signedRupees(perf.worst_trade)}`} />
        <Stat label="Win/loss streak" value={`${perf.longest_winning_streak} / ${perf.longest_losing_streak}`} />
      </div>

      {perf.monthly.length ? (
        <div>
          <div className="label-eyebrow mb-1">Monthly realized P&L</div>
          <div className="space-y-1">
            {perf.monthly.map((m) => (
              <div key={m.month} className="flex items-center justify-between text-2xs">
                <span className="text-content-muted">{m.month}</span>
                <span className={cn('tabular', pnlTone(m.realized_pnl))}>{signedRupees(m.realized_pnl)}</span>
              </div>
            ))}
          </div>
        </div>
      ) : null}

      {equity.length ? (
        <div>
          <div className="label-eyebrow mb-1">Equity snapshots</div>
          <div className="space-y-1">
            {equity.map((pt) => (
              <div key={pt.at} className="flex items-center justify-between text-2xs">
                <span className="text-content-muted">{pt.at}</span>
                <span className="tabular text-content">{rupees(pt.equity)}</span>
              </div>
            ))}
          </div>
        </div>
      ) : (
        <p className="text-2xs text-content-faint">
          No equity snapshots yet. Snapshots record the equity curve over time.
        </p>
      )}
      <p className="text-2xs text-content-faint">
        Metrics are computed from closed trades only. {perf.formula_notes.win_rate ? `Win rate = ${perf.formula_notes.win_rate}.` : ''}
      </p>
    </div>
  )
}
