import { useState } from 'react'
import { RefreshCw } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { ErrorState } from '@/components/states/error-state'
import { LoadingState } from '@/components/states/loading-state'
import { BreadthPanel } from '@/components/market/BreadthPanel'
import { BriefingPanel } from '@/components/market/BriefingPanel'
import { DataSourceBanner } from '@/components/market/DataSourceBanner'
import { IndexCard } from '@/components/market/IndexCard'
import { LevelsPanel } from '@/components/market/LevelsPanel'
import { PriceChart } from '@/components/market/PriceChart'
import { RegimePanel } from '@/components/market/RegimePanel'
import { SectorHeatmap } from '@/components/market/SectorHeatmap'
import { VolatilityPanel } from '@/components/market/VolatilityPanel'
import { useMarketOverview } from '@/hooks/useMarket'
import { cn } from '@/lib/utils'

export default function MarketIntelligence() {
  const market = useMarketOverview()
  const [expanded, setExpanded] = useState<string | null>(null)

  if (market.loading && !market.data) {
    return (
      <div className="mx-auto max-w-6xl">
        <Card>
          <CardContent>
            <LoadingState message="Downloading and analysing market data — this can take up to a minute on the first load" />
          </CardContent>
        </Card>
      </div>
    )
  }

  if (market.error && !market.data) {
    return (
      <div className="mx-auto max-w-3xl">
        <ErrorState
          title="Market data could not be loaded"
          hint="The backend fetches this from Yahoo Finance. If it is rate limiting, waiting a few minutes usually clears it. No figures are shown rather than estimated ones."
          detail={market.error}
          onRetry={market.refetch}
        />
      </div>
    )
  }

  if (!market.data) return null

  const data = market.data
  const benchmark = data.indices.find((i) => i.key === 'nifty50') ?? data.indices[0]

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-content">
            Market Intelligence
          </h1>
          <p className="text-xs text-content-muted">
            What the whole market is doing, before looking at any single stock.
          </p>
        </div>
        <Button variant="soft" size="sm" onClick={market.refetch} disabled={market.refreshing}>
          <RefreshCw className={cn('h-3 w-3', market.refreshing && 'animate-spin')} aria-hidden />
          {market.refreshing ? 'Refreshing' : 'Refresh'}
        </Button>
      </header>

      <DataSourceBanner source={data.source} />

      <div className="grid gap-5 lg:grid-cols-5">
        <div className="lg:col-span-3">
          <RegimePanel regime={data.regime} />
        </div>
        <div className="lg:col-span-2">
          <BreadthPanel breadth={data.breadth} />
        </div>
      </div>

      <section className="space-y-3">
        <div className="flex items-baseline justify-between">
          <h2 className="text-base font-semibold tracking-tight text-content">Indices</h2>
          <span className="text-2xs text-content-faint">Click a card to expand its chart</span>
        </div>
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {data.indices.map((index) => (
            <button
              key={index.key}
              type="button"
              onClick={() => setExpanded(expanded === index.key ? null : index.key)}
              className="text-left"
              aria-expanded={expanded === index.key}
            >
              <IndexCard index={index} expanded={expanded === index.key} />
            </button>
          ))}
        </div>
      </section>

      {benchmark && benchmark.available ? (
        <Card>
          <CardHeader>
            <CardTitle>{benchmark.name} — daily</CardTitle>
            <span className="text-2xs text-content-faint">
              with support and resistance zones
            </span>
          </CardHeader>
          <CardContent>
            <PriceChart
              candles={benchmark.history}
              height={260}
              zones={[
                ...data.levels.support.map((z) => ({
                  lower: z.lower,
                  upper: z.upper,
                  kind: 'support',
                })),
                ...data.levels.resistance.map((z) => ({
                  lower: z.lower,
                  upper: z.upper,
                  kind: 'resistance',
                })),
              ]}
            />
          </CardContent>
        </Card>
      ) : null}

      <SectorHeatmap sectors={data.sectors} />

      <div className="grid gap-5 lg:grid-cols-2">
        <VolatilityPanel volatility={data.volatility} />
        <LevelsPanel levels={data.levels} indexName={benchmark?.name ?? 'index'} />
      </div>

      <BriefingPanel briefing={data.briefing} />
    </div>
  )
}
