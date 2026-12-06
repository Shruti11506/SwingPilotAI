import { AlertOctagon, TriangleAlert } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'
import type { Drawdown, LossLimit, PortfolioRisk } from '@/types/risk'

function rupees(value: number | null | undefined): string {
  if (value === null || value === undefined) return '—'
  return `₹${value.toLocaleString('en-IN', { maximumFractionDigits: 0 })}`
}

function Stat({ label, value, tone }: { label: string; value: string; tone?: string }) {
  return (
    <div className="rounded-md border border-line bg-surface p-2.5">
      <div className="label-eyebrow truncate">{label}</div>
      <div className={cn('tabular mt-0.5 text-sm font-medium', tone ?? 'text-content')}>{value}</div>
    </div>
  )
}

/** Portfolio risk totals, loss limits, drawdown, positions, exposure and alerts. */
export function PortfolioOverview({
  portfolio,
  lossLimits,
  drawdown,
}: {
  portfolio: PortfolioRisk
  lossLimits: LossLimit[] | null
  drawdown: Drawdown | null
}) {
  const alerts = [...portfolio.breaches, ...portfolio.warnings]

  return (
    <div className="space-y-4">
      <div className="grid gap-2 grid-cols-2 lg:grid-cols-4">
        <Stat label="Total capital" value={rupees(portfolio.total_capital)} />
        <Stat label="Available cash" value={rupees(portfolio.available_cash)} />
        <Stat label="Deployed" value={`${rupees(portfolio.total_deployed)} · ${portfolio.deployment_pct.toFixed(0)}%`} />
        <Stat
          label="Portfolio risk"
          value={`${rupees(portfolio.total_planned_risk)} · ${portfolio.portfolio_risk_pct.toFixed(1)}%`}
          tone={portfolio.breaches.length ? 'text-bear' : 'text-content'}
        />
        <Stat label="Remaining risk capacity" value={rupees(portfolio.remaining_risk_capacity)} />
        <Stat
          label="Unrealized P&L"
          value={portfolio.total_unrealized === null ? 'not measured' : rupees(portfolio.total_unrealized)}
          tone={(portfolio.total_unrealized ?? 0) >= 0 ? 'text-bull' : 'text-bear'}
        />
        {portfolio.total_gap_risk > 0 ? (
          <Stat label="Gap risk (breached stops)" value={rupees(portfolio.total_gap_risk)} tone="text-bear" />
        ) : null}
        <Stat label="Open positions" value={String(portfolio.position_count)} />
      </div>

      {drawdown && drawdown.data_available ? (
        <div
          className={cn(
            'rounded-md border p-2.5',
            drawdown.action === 'trading_blocked' || drawdown.action === 'reduced_risk'
              ? 'border-bear/30 bg-bear/5'
              : drawdown.action === 'caution'
                ? 'border-caution/30 bg-caution/5'
                : 'border-line bg-surface',
          )}
        >
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="label-eyebrow">Drawdown</span>
            <Badge
              variant={
                drawdown.action === 'normal' ? 'outline' : drawdown.action === 'caution' ? 'caution' : 'bear'
              }
            >
              {drawdown.action.replace(/_/g, ' ')}
            </Badge>
            <span className="tabular text-2xs text-content-muted">
              {drawdown.drawdown_pct.toFixed(1)}% from peak {rupees(drawdown.peak_equity)}
            </span>
          </div>
          <p className="mt-1 text-2xs leading-relaxed text-content-muted">{drawdown.reason}</p>
        </div>
      ) : drawdown ? (
        <p className="text-2xs leading-relaxed text-content-faint">{drawdown.note}</p>
      ) : null}

      {lossLimits && lossLimits.length ? (
        <div className="grid gap-2 sm:grid-cols-2">
          {lossLimits.map((limit) => (
            <div
              key={limit.period}
              className={cn(
                'rounded-md border p-2.5',
                limit.state === 'blocked'
                  ? 'border-bear/30 bg-bear/5'
                  : limit.state === 'warning'
                    ? 'border-caution/30 bg-caution/5'
                    : 'border-line bg-surface',
              )}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="label-eyebrow capitalize">{limit.period} loss limit</span>
                <Badge
                  variant={limit.state === 'ok' ? 'outline' : limit.state === 'warning' ? 'caution' : 'bear'}
                >
                  {limit.utilization_pct.toFixed(0)}% used
                </Badge>
              </div>
              <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-surface-sunken">
                <div
                  className={cn(
                    'h-full rounded-full',
                    limit.state === 'blocked' ? 'bg-bear' : limit.state === 'warning' ? 'bg-caution' : 'bg-accent',
                  )}
                  style={{ width: `${Math.min(100, limit.utilization_pct)}%` }}
                />
              </div>
              <p className="mt-1 text-2xs leading-relaxed text-content-muted">{limit.reason}</p>
            </div>
          ))}
        </div>
      ) : null}

      {alerts.length ? (
        <div className="rounded-md border border-caution/30 bg-caution/5 p-2.5">
          <div className="flex items-center gap-1.5">
            <TriangleAlert className="h-3.5 w-3.5 text-caution" aria-hidden />
            <span className="label-eyebrow text-caution">Risk alerts</span>
          </div>
          <ul className="mt-1.5 space-y-1">
            {portfolio.breaches.map((b) => (
              <li key={b} className="flex gap-1.5 text-2xs leading-relaxed text-bear">
                <AlertOctagon className="mt-0.5 h-3 w-3 shrink-0" aria-hidden />
                <span>{b}</span>
              </li>
            ))}
            {portfolio.warnings.map((w) => (
              <li key={w} className="text-2xs leading-relaxed text-content-muted">· {w}</li>
            ))}
          </ul>
        </div>
      ) : null}

      {portfolio.positions.length ? (
        <div className="overflow-x-auto">
          <table className="w-full text-2xs">
            <thead>
              <tr className="border-b border-line text-left text-content-faint">
                <th className="py-1.5 pr-2 font-medium">Symbol</th>
                <th className="py-1.5 pr-2 text-right font-medium">Qty</th>
                <th className="py-1.5 pr-2 text-right font-medium">Entry</th>
                <th className="py-1.5 pr-2 text-right font-medium">Now</th>
                <th className="py-1.5 pr-2 text-right font-medium">Stop</th>
                <th className="py-1.5 pr-2 text-right font-medium">P&L</th>
                <th className="py-1.5 pr-2 text-right font-medium">Risk@stop</th>
                <th className="py-1.5 font-medium">Status</th>
              </tr>
            </thead>
            <tbody>
              {portfolio.positions.map((p) => (
                <tr key={p.symbol} className="border-b border-line last:border-0">
                  <td className="py-1.5 pr-2 text-content">{p.symbol}</td>
                  <td className="tabular py-1.5 pr-2 text-right text-content">{p.quantity}</td>
                  <td className="tabular py-1.5 pr-2 text-right text-content-muted">{p.entry_price}</td>
                  <td className="tabular py-1.5 pr-2 text-right text-content-muted">
                    {p.current_price ?? '—'}
                  </td>
                  <td className="tabular py-1.5 pr-2 text-right text-content-muted">{p.stop_loss ?? '—'}</td>
                  <td
                    className={cn(
                      'tabular py-1.5 pr-2 text-right',
                      p.unrealized_pnl === null ? 'text-content-faint' : p.unrealized_pnl >= 0 ? 'text-bull' : 'text-bear',
                    )}
                  >
                    {p.unrealized_pnl === null ? '—' : rupees(p.unrealized_pnl)}
                  </td>
                  <td className="tabular py-1.5 pr-2 text-right text-content-muted">
                    {p.stop_breached ? (
                      <span className="text-bear">breached</span>
                    ) : (
                      rupees(p.current_risk_at_stop)
                    )}
                  </td>
                  <td className="py-1.5 text-content-faint">{p.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="text-2xs leading-relaxed text-content-faint">
          No open positions recorded. Add positions to track portfolio risk, or use the
          sizing calculator to plan one.
        </p>
      )}

      {portfolio.sector_exposure.length ? (
        <div>
          <div className="label-eyebrow">Sector exposure</div>
          <ul className="mt-1 space-y-1">
            {portfolio.sector_exposure.map((b) => (
              <li key={b.key} className="rounded-md border border-line bg-surface px-2.5 py-2">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs text-content">{b.key}</span>
                  <span className="tabular text-2xs text-content-muted">
                    {rupees(b.capital)} · {b.exposure_pct.toFixed(1)}%
                    {b.over_limit ? <span className="ml-1 text-bear">over limit</span> : null}
                  </span>
                </div>
                <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-surface-sunken">
                  <div
                    className={cn('h-full rounded-full', b.over_limit ? 'bg-bear' : 'bg-accent')}
                    style={{ width: `${Math.min(100, b.exposure_pct)}%` }}
                  />
                </div>
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {portfolio.notes.map((n) => (
        <p key={n} className="text-2xs leading-relaxed text-content-faint">{n}</p>
      ))}
    </div>
  )
}
