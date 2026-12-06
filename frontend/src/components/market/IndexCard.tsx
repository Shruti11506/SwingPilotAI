import { Card, CardContent } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { PriceChart } from './PriceChart'
import { cn } from '@/lib/utils'
import type { IndexSummary } from '@/types/market'

const TREND_VARIANT: Record<string, 'bull' | 'bear' | 'neutral'> = {
  strong_bullish: 'bull',
  bullish: 'bull',
  neutral: 'neutral',
  bearish: 'bear',
  strong_bearish: 'bear',
}

export function IndexCard({ index, expanded = false }: { index: IndexSummary; expanded?: boolean }) {
  if (!index.available) {
    return (
      <Card className="border-dashed">
        <CardContent className="space-y-1">
          <div className="text-sm font-medium text-content">{index.name}</div>
          <p className="text-2xs text-content-faint">{index.unavailable_reason}</p>
          <p className="text-2xs text-content-faint">
            No value is shown rather than an estimated one.
          </p>
        </CardContent>
      </Card>
    )
  }

  const up = (index.change ?? 0) >= 0

  return (
    <Card>
      <CardContent className="space-y-2.5">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <div className="truncate text-sm font-semibold text-content">{index.name}</div>
            <div className="text-2xs text-content-faint">
              {index.symbol} · {index.as_of}
            </div>
          </div>
          {index.trend ? (
            <Badge variant={TREND_VARIANT[index.trend.classification] ?? 'neutral'}>
              {index.trend.label}
            </Badge>
          ) : null}
        </div>

        <div className="flex items-baseline gap-2">
          <span className="tabular text-xl font-semibold text-content">
            {index.last_close?.toLocaleString('en-IN', { maximumFractionDigits: 2 })}
          </span>
          <span className={cn('tabular text-sm font-medium', up ? 'text-bull' : 'text-bear')}>
            {up ? '+' : ''}
            {index.change?.toFixed(2)} ({up ? '+' : ''}
            {index.change_pct?.toFixed(2)}%)
          </span>
        </div>

        <PriceChart candles={index.history} height={expanded ? 180 : 72} />

        {expanded && index.trend ? (
          <dl className="grid grid-cols-2 gap-x-4 gap-y-1.5 pt-1 text-2xs sm:grid-cols-4">
            {(['ema20', 'ema50', 'ema200'] as const).map((key) => (
              <div key={key}>
                <dt className="text-content-faint">{key.toUpperCase()}</dt>
                <dd className="tabular text-content">
                  {index.trend?.emas[key]?.toLocaleString('en-IN', { maximumFractionDigits: 1 }) ?? '—'}
                </dd>
              </div>
            ))}
            <div>
              <dt className="text-content-faint">Momentum (20d)</dt>
              <dd className="tabular text-content">
                {index.trend.momentum_pct !== null ? `${index.trend.momentum_pct > 0 ? '+' : ''}${index.trend.momentum_pct}%` : '—'}
              </dd>
            </div>
          </dl>
        ) : null}
      </CardContent>
    </Card>
  )
}
