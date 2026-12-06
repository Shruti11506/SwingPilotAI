import type { JournalStats } from './types'

interface Props {
  stats: JournalStats
}

function Stat({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <div className="bg-white border border-stone-200 rounded-lg p-3">
      <div className="text-xs text-stone-500">{label}</div>
      <div className="text-lg font-semibold text-stone-900 mt-0.5">{value}</div>
      {sub && <div className="text-xs text-stone-400 mt-0.5">{sub}</div>}
    </div>
  )
}

function Bar({ label, value, total }: { label: string; value: number; total: number }) {
  const pct = total > 0 ? Math.round((value / total) * 100) : 0
  return (
    <div className="mb-2">
      <div className="flex justify-between text-xs mb-1">
        <span className="text-stone-700 truncate max-w-[140px]">{label}</span>
        <span className="text-stone-500">{value} ({pct}%)</span>
      </div>
      <div className="h-1.5 bg-stone-100 rounded-full overflow-hidden">
        <div className="h-full bg-stone-700 rounded-full" style={{ width: `${pct}%` }} />
      </div>
    </div>
  )
}

export function StatsPanel({ stats }: Props) {
  const totalBySetup = stats.by_setup.reduce((s, r) => s + r.count, 0)

  return (
    <div className="space-y-6">
      {/* KPI row */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <Stat label="Win Rate" value={`${(stats.win_rate * 100).toFixed(1)}%`} sub={`${stats.closed_entries} closed`} />
        <Stat label="Avg R-Multiple" value={`${stats.avg_r_multiple >= 0 ? '+' : ''}${stats.avg_r_multiple.toFixed(2)}R`} />
        <Stat label="Profit Factor" value={stats.profit_factor === Infinity ? '∞' : stats.profit_factor.toFixed(2)} />
        <Stat label="Expectancy" value={`${stats.expectancy >= 0 ? '+' : ''}$${stats.expectancy.toFixed(2)}`} sub="per trade" />
        <Stat label="Process Score" value={`${stats.avg_process_score.toFixed(0)}/100`} sub="avg quality" />
        <Stat label="Plan Follow" value={`${(stats.plan_follow_rate * 100).toFixed(0)}%`} />
        <Stat label="Avg Emotion" value={`${stats.avg_emotion_score.toFixed(1)}/10`} />
        <Stat label="Max Drawdown" value={`${(stats.max_drawdown_pct * 100).toFixed(1)}%`} />
      </div>

      {/* Streak */}
      <div className="bg-white border border-stone-200 rounded-lg p-4">
        <h3 className="text-xs font-semibold text-stone-500 uppercase tracking-wide mb-3">Streak</h3>
        <div className="flex gap-6 text-sm">
          <div>
            <span className="text-stone-500">Current </span>
            <span className={`font-semibold ${stats.streak.current_type === 'win' ? 'text-emerald-700' : 'text-red-600'}`}>
              {stats.streak.current} {stats.streak.current_type ?? '—'}
            </span>
          </div>
          <div>
            <span className="text-stone-500">Best win streak </span>
            <span className="font-semibold text-emerald-700">{stats.streak.best_win}</span>
          </div>
          <div>
            <span className="text-stone-500">Worst loss streak </span>
            <span className="font-semibold text-red-600">{stats.streak.worst_loss}</span>
          </div>
        </div>
      </div>

      {/* By Setup */}
      {stats.by_setup.length > 0 && (
        <div className="bg-white border border-stone-200 rounded-lg p-4">
          <h3 className="text-xs font-semibold text-stone-500 uppercase tracking-wide mb-3">By Setup Type</h3>
          {stats.by_setup.map(row => (
            <div key={row.value} className="mb-3">
              <Bar label={row.value} value={row.count} total={totalBySetup} />
              <div className="flex gap-4 text-xs text-stone-400 mt-0.5">
                <span>WR {(row.win_rate * 100).toFixed(0)}%</span>
                <span>PF {row.profit_factor.toFixed(2)}</span>
                <span>Avg PnL ${row.avg_pnl.toFixed(0)}</span>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* By Market Condition */}
      {stats.by_market_condition.length > 0 && (
        <div className="bg-white border border-stone-200 rounded-lg p-4">
          <h3 className="text-xs font-semibold text-stone-500 uppercase tracking-wide mb-3">By Market Condition</h3>
          {stats.by_market_condition.map(row => (
            <div key={row.value} className="flex justify-between text-sm py-1 border-b border-stone-50 last:border-0">
              <span className="text-stone-700">{row.value}</span>
              <span className={row.total_pnl >= 0 ? 'text-emerald-700' : 'text-red-600'}>
                {row.total_pnl >= 0 ? '+' : ''}${row.total_pnl.toFixed(0)} ({(row.win_rate * 100).toFixed(0)}% WR)
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
