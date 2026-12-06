import { Link } from 'react-router-dom'
import { ArrowRight, Gauge } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from '@/components/ui/card'
import { ErrorState } from '@/components/states/error-state'
import { LoadingState } from '@/components/states/loading-state'
import { useMarketSnapshot } from '@/hooks/useMarket'
import { cn } from '@/lib/utils'

const POSTURE_STYLE: Record<string, string> = {
  aggressive: 'text-bull',
  selective: 'text-accent-deep',
  defensive: 'text-caution',
  no_edge: 'text-content-muted',
}

/** Real market state on the landing dashboard, from the Phase 2 API. */
export function MarketSnapshotCard() {
  const market = useMarketSnapshot()

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center gap-2">
          <Gauge className="h-4 w-4 text-accent" aria-hidden />
          <CardTitle>Market right now</CardTitle>
        </div>
        {market.data?.source.delayed ? <Badge variant="caution">Delayed data</Badge> : null}
      </CardHeader>

      <CardContent>
        {market.loading && !market.data ? (
          <LoadingState message="Reading the market" />
        ) : market.error ? (
          <ErrorState
            title="Market data unavailable"
            hint="Nothing is estimated in its place. The Market Intelligence page shows the full reason."
            detail={market.error}
            onRetry={market.refetch}
          />
        ) : market.data ? (
          <div className="space-y-3">
            <div>
              <div className="text-lg font-semibold tracking-tight text-content">
                {market.data.regime.label}
              </div>
              <div className={cn('text-xs font-medium', POSTURE_STYLE[market.data.regime.posture])}>
                {market.data.regime.posture_label} — {market.data.regime.posture_detail}
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              {market.data.indices
                .filter((i) => i.available)
                .slice(0, 4)
                .map((index) => (
                  <div key={index.key}>
                    <div className="label-eyebrow truncate">{index.name}</div>
                    <div className="tabular text-sm text-content">
                      {index.last_close?.toLocaleString('en-IN', { maximumFractionDigits: 2 })}
                      <span
                        className={cn(
                          'ml-1.5 text-2xs font-medium',
                          (index.change_pct ?? 0) >= 0 ? 'text-bull' : 'text-bear',
                        )}
                      >
                        {(index.change_pct ?? 0) >= 0 ? '+' : ''}
                        {index.change_pct?.toFixed(2)}%
                      </span>
                    </div>
                  </div>
                ))}
            </div>
          </div>
        ) : null}
      </CardContent>

      <CardFooter className="flex items-center justify-between">
        <span>{market.data?.source.as_of_note ?? 'Awaiting data'}</span>
        <Link
          to="/market-intelligence"
          className="inline-flex items-center gap-1 font-medium text-accent hover:underline"
        >
          Full analysis
          <ArrowRight className="h-3 w-3" aria-hidden />
        </Link>
      </CardFooter>
    </Card>
  )
}
