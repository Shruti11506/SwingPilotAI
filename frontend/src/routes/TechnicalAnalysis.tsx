import { useSearchParams } from 'react-router-dom'
import { useEffect, useState, type FormEvent } from 'react'
import { LineChart, Search } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from '@/components/ui/card'
import { EmptyState } from '@/components/states/empty-state'
import { ErrorState } from '@/components/states/error-state'
import { LoadingState } from '@/components/states/loading-state'
import { AnalysisSection } from '@/components/technical/AnalysisSection'
import { CandlestickChart } from '@/components/technical/CandlestickChart'
import { IndicatorPanel } from '@/components/technical/IndicatorPanel'
import { SetupCard } from '@/components/technical/SetupCard'
import { api, ApiError } from '@/lib/api'
import { cn } from '@/lib/utils'
import type { ChartData, TechnicalReport } from '@/types/technical'

const TREND_TONE: Record<string, 'bull' | 'bear' | 'caution' | 'neutral'> = {
  strong_bullish: 'bull', bullish: 'bull', neutral: 'neutral',
  bearish: 'bear', strong_bearish: 'bear',
}

function Stat({ label, value, tone }: { label: string; value: string; tone?: string }) {
  return (
    <div>
      <div className="label-eyebrow truncate">{label}</div>
      <div className={cn('tabular mt-0.5 text-sm font-medium text-content', tone)}>{value}</div>
    </div>
  )
}

export default function TechnicalAnalysis() {
  const [searchParams, setSearchParams] = useSearchParams()

  // Auto-search if navigated here with ?symbol=X
  useEffect(() => {
    const sym = searchParams.get('symbol')
    if (sym) {
      const upper = sym.toUpperCase()
      setSymbol(upper)
      setQuery(upper)
      setSearchParams({}, { replace: true })
    }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const [symbol, setSymbol] = useState('')
  const [query, setQuery] = useState<string | null>(null)
  const [timeframe, setTimeframe] = useState<'daily' | 'weekly'>('daily')
  const [report, setReport] = useState<TechnicalReport | null>(null)
  const [chart, setChart] = useState<ChartData | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!query) return
    let cancelled = false
    setLoading(true)
    setError(null)
    Promise.all([api.analyzeStock(query, timeframe), api.technicalChart(query, timeframe)])
      .then(([r, c]) => {
        if (cancelled) return
        setReport(r)
        setChart(c)
      })
      .catch((err) => {
        if (cancelled) return
        setReport(null)
        setChart(null)
        setError(err instanceof ApiError ? err.message : String(err))
      })
      .finally(() => !cancelled && setLoading(false))
    return () => { cancelled = true }
  }, [query, timeframe])

  function submit(event: FormEvent) {
    event.preventDefault()
    if (symbol.trim()) setQuery(symbol.trim().toUpperCase())
  }

  const overlays = chart
    ? [
        { key: 'ema20', values: chart.ema20, color: 'hsl(var(--accent))', label: 'EMA 20' },
        { key: 'ema50', values: chart.ema50, color: 'hsl(var(--caution))', label: 'EMA 50' },
        { key: 'ema200', values: chart.ema200, color: 'hsl(var(--content-faint))', label: 'EMA 200' },
      ]
    : []

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-content">Technical Analysis</h1>
          <p className="text-xs text-content-muted">
            Deterministic chart analysis for one stock. Every reading is calculated, and
            anything that cannot be calculated says so.
          </p>
        </div>
        <div className="flex items-center gap-0.5 rounded-md border border-line bg-surface p-0.5">
          {(['daily', 'weekly'] as const).map((t) => (
            <button
              key={t}
              type="button"
              onClick={() => setTimeframe(t)}
              aria-pressed={timeframe === t}
              className={cn(
                'tab-pill px-2.5 py-1 text-2xs capitalize',
                timeframe === t ? 'tab-pill-active' : 'tab-pill-idle',
              )}
            >
              {t}
            </button>
          ))}
        </div>
      </header>

      <Card>
        <CardContent>
          <form onSubmit={submit} className="flex gap-2">
            <div className="relative flex-1">
              <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-content-faint" aria-hidden />
              <input
                value={symbol}
                onChange={(e) => setSymbol(e.target.value)}
                placeholder="NSE symbol, for example RELIANCE or TCS"
                aria-label="Stock symbol"
                className="h-9 w-full rounded-md border border-line bg-surface pl-8 pr-3 text-xs"
              />
            </div>
            <Button type="submit" variant="primary" disabled={loading}>
              {loading ? 'Analysing…' : 'Analyse'}
            </Button>
          </form>
        </CardContent>
      </Card>

      {loading ? (
        <Card><CardContent><LoadingState message="Downloading history and running the engines" /></CardContent></Card>
      ) : null}

      {error ? (
        <ErrorState
          title="Could not analyse that symbol"
          hint="Check the symbol, or the provider may be rate limiting. No partial analysis is shown."
          detail={error}
          onRetry={() => setQuery(query)}
        />
      ) : null}

      {report && !loading ? (
        <>
          {/* header + score */}
          <Card>
            <CardHeader>
              <div>
                <CardTitle className="text-base">
                  {report.symbol.replace('.NS', '')} · {report.name}
                </CardTitle>
                <p className="text-2xs text-content-faint">
                  {report.exchange} · {report.timeframe} · {report.candles_analysed} candles ·
                  session {report.as_of ?? 'unknown'}
                </p>
              </div>
              <div className="flex items-center gap-1.5">
                {report.delayed ? <Badge variant="caution">Delayed</Badge> : null}
                {report.data_quality && report.data_quality.status !== 'ok' ? (
                  <Badge variant="caution">{report.data_quality.status}</Badge>
                ) : null}
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex flex-wrap items-baseline gap-3">
                <span className="tabular text-2xl font-semibold text-content">
                  {report.price?.toLocaleString('en-IN') ?? '—'}
                </span>
                {report.change_pct !== null ? (
                  <span className={cn('tabular text-sm font-medium',
                    report.change_pct >= 0 ? 'text-bull' : 'text-bear')}>
                    {report.change_pct >= 0 ? '+' : ''}{report.change}{' '}
                    ({report.change_pct >= 0 ? '+' : ''}{report.change_pct}%)
                  </span>
                ) : null}
                {report.score?.total !== null && report.score ? (
                  <span className="ml-auto flex items-center gap-2">
                    <span className="label-eyebrow">Technical score</span>
                    <span className="tabular rounded-md border border-accent/30 bg-accent-soft px-2 py-1 text-sm font-semibold text-accent-deep">
                      {report.score.total?.toFixed(0)}
                    </span>
                  </span>
                ) : null}
              </div>

              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7">
                <Stat label="Trend" value={report.trend?.label ?? '—'} />
                <Stat label="Momentum" value={report.momentum?.label ?? '—'} />
                <Stat label="Structure" value={report.structure?.label ?? '—'} />
                <Stat label="Volume" value={report.volume?.label ?? '—'} />
                <Stat label="Volatility" value={report.volatility?.label ?? '—'} />
                <Stat label="RS vs index" value={
                  report.relative_strength_1m !== null ? `${report.relative_strength_1m > 0 ? '+' : ''}${report.relative_strength_1m}%` : '—'
                } />
                <Stat label="Setup" value={report.setups?.conclusion ?? '—'} />
              </div>

              {report.score ? (
                <p className="rounded-md bg-surface-raised/60 px-3 py-2 text-2xs leading-relaxed text-content-muted">
                  {report.score.interpretation} {report.score.disclaimer}
                </p>
              ) : null}
            </CardContent>
            <CardFooter>
              Source {report.source ?? 'unknown'} · delayed end-of-day data ·
              {report.data_quality?.issues.length
                ? ` ${report.data_quality.issues.length} data issue(s) recorded`
                : ' no data issues'}
            </CardFooter>
          </Card>

          {/* chart */}
          {chart ? (
            <Card>
              <CardHeader>
                <CardTitle>Price, volume and zones</CardTitle>
                <span className="text-2xs text-content-faint">{chart.candles.length} candles</span>
              </CardHeader>
              <CardContent className="space-y-3">
                <CandlestickChart candles={chart.candles} overlays={overlays} zones={chart.zones} />
                <div className="grid gap-3 lg:grid-cols-2">
                  <IndicatorPanel
                    title="RSI 14"
                    valueLabel={report.indicators?.rsi14?.toFixed(1)}
                    series={[{ key: 'rsi', values: chart.rsi14, color: 'hsl(var(--accent))', label: 'RSI' }]}
                    bands={[{ value: 70, label: '70' }, { value: 30, label: '30' }]}
                  />
                  <IndicatorPanel
                    title="MACD 12/26/9"
                    valueLabel={report.indicators?.macd_histogram?.toFixed(3)}
                    series={chart.macd ? [
                      { key: 'line', values: chart.macd.line, color: 'hsl(var(--accent))', label: 'MACD' },
                      { key: 'signal', values: chart.macd.signal, color: 'hsl(var(--caution))', label: 'Signal' },
                    ] : []}
                    histogram={chart.macd?.histogram}
                  />
                </div>
              </CardContent>
            </Card>
          ) : null}

          {/* setups */}
          <Card>
            <CardHeader>
              <CardTitle>Swing setups</CardTitle>
              <Badge variant={report.setups?.conclusion === 'NO VALID SETUP' ? 'outline' : 'accent'}>
                {report.setups?.conclusion}
              </Badge>
            </CardHeader>
            <CardContent className="space-y-3">
              {report.setups?.conclusion === 'NO VALID SETUP' ? (
                <div className="rounded-md bg-surface-raised/60 px-3 py-2.5">
                  <p className="text-xs text-content">
                    No setup currently qualifies. That is a result, not a failure.
                  </p>
                  <ul className="mt-1.5 space-y-0.5">
                    {report.setups.reasons_no_setup.map((r) => (
                      <li key={r} className="text-2xs text-content-muted">· {r}</li>
                    ))}
                  </ul>
                </div>
              ) : null}
              {report.setups?.setups.map((s) => (
                <SetupCard key={s.key} setup={s} levels={report.trade_levels[s.key]} />
              ))}
            </CardContent>
          </Card>

          {/* expandable analysis */}
          <Card>
            <CardHeader><CardTitle>Analysis detail</CardTitle></CardHeader>
            <CardContent className="p-0">
              <AnalysisSection
                title="Trend"
                verdict={report.trend ? `${report.trend.label} · ADX ${report.trend.adx ?? '—'} (${report.trend.trend_strength ?? 'unknown'})` : null}
                verdictTone={TREND_TONE[report.trend?.classification ?? 'neutral']}
                evidence={report.trend?.evidence}
                conflicts={report.trend?.conflicts}
                unavailable={report.trend?.unavailable}
                defaultOpen
              >
                {report.trend ? (
                  <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                    {(['ema20', 'ema50', 'ema200'] as const).map((k) => (
                      <Stat key={k} label={k.toUpperCase()} value={report.trend?.emas[k]?.toFixed(2) ?? '—'} />
                    ))}
                    <Stat label="Consistency" value={report.trend.consistency_pct !== null ? `${report.trend.consistency_pct}%` : '—'} />
                  </div>
                ) : null}
              </AnalysisSection>

              <AnalysisSection
                title="Momentum"
                verdict={report.momentum ? `${report.momentum.label} · RSI ${report.momentum.rsi14 ?? '—'}` : null}
                evidence={report.momentum?.evidence}
                conflicts={report.momentum?.conflicts}
                unavailable={report.momentum?.unavailable}
              >
                {report.momentum?.rsi_interpretation ? (
                  <p className="text-2xs leading-relaxed text-content-muted">
                    {report.momentum.rsi_interpretation}
                  </p>
                ) : null}
              </AnalysisSection>

              <AnalysisSection
                title="Volume"
                verdict={report.volume ? `${report.volume.label}${report.volume.relative ? ` · ${report.volume.relative}x average` : ''}` : null}
                evidence={report.volume?.evidence}
                conflicts={report.volume?.conflicts}
                unavailable={report.volume?.unavailable}
              >
                {report.volume?.interpretation ? (
                  <p className="text-2xs leading-relaxed text-content-muted">{report.volume.interpretation}</p>
                ) : null}
              </AnalysisSection>

              <AnalysisSection
                title="Price structure"
                verdict={report.structure ? `${report.structure.label} · ${report.structure.confirmed ? 'confirmed' : 'tentative'}` : null}
                evidence={report.structure?.evidence}
                conflicts={report.structure?.conflicts}
                unavailable={report.structure?.unavailable}
              />

              <AnalysisSection
                title="Support and resistance"
                verdict={report.levels ? `${report.levels.support.length} support · ${report.levels.resistance.length} resistance zones` : null}
                evidence={report.levels?.evidence}
                unavailable={report.levels?.unavailable}
              >
                {report.levels ? (
                  <>
                    <p className="text-2xs text-content-faint">{report.levels.method}</p>
                    <ul className="space-y-1">
                      {[...report.levels.resistance, ...report.levels.support].map((z) => (
                        <li key={`${z.kind}-${z.lower}`} className="flex items-center justify-between gap-2 rounded border border-line px-2 py-1.5">
                          <span className={cn('text-2xs font-medium', z.kind === 'support' ? 'text-bull' : 'text-bear')}>
                            {z.kind}
                          </span>
                          <span className="tabular text-2xs text-content">
                            {z.lower.toLocaleString('en-IN')} – {z.upper.toLocaleString('en-IN')}
                          </span>
                          <span className="text-2xs text-content-faint">
                            {z.touches} touches · strength {z.strength.toFixed(0)} · {z.distance_pct}%
                          </span>
                        </li>
                      ))}
                    </ul>
                  </>
                ) : null}
              </AnalysisSection>

              <AnalysisSection
                title="Volatility"
                verdict={report.volatility ? `${report.volatility.label} · ATR ${report.volatility.atr_pct ?? '—'}%` : null}
                evidence={report.volatility?.evidence}
                unavailable={report.volatility?.unavailable}
              >
                {report.volatility?.implication ? (
                  <p className="text-2xs leading-relaxed text-content-muted">{report.volatility.implication}</p>
                ) : null}
              </AnalysisSection>

              {report.score ? (
                <AnalysisSection title="Score breakdown" verdict={`${report.score.total ?? '—'} / 100`}>
                  <ul className="space-y-1.5">
                    {report.score.components.map((c) => (
                      <li key={c.key} className="flex items-center gap-2 text-2xs">
                        <span className="w-32 shrink-0 truncate text-content-muted">{c.label}</span>
                        <span className="w-8 shrink-0 text-content-faint">{c.weight}</span>
                        {c.value !== null ? (
                          <>
                            <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-surface-sunken">
                              <div className="h-full rounded-full bg-accent" style={{ width: `${c.value * 100}%` }} />
                            </div>
                            <span className="tabular w-10 text-right text-content-muted">+{c.points?.toFixed(1)}</span>
                          </>
                        ) : (
                          <span className="flex-1 text-content-faint">no data</span>
                        )}
                      </li>
                    ))}
                  </ul>
                  <p className="text-2xs text-content-faint">
                    Coverage {(report.score.coverage * 100).toFixed(0)}% · data-quality factor{' '}
                    {report.score.data_quality_factor.toFixed(2)}
                  </p>
                </AnalysisSection>
              ) : null}
            </CardContent>
          </Card>

          {report.cannot_calculate.length ? (
            <Card>
              <CardHeader><CardTitle>Could not be calculated</CardTitle></CardHeader>
              <CardContent>
                <ul className="space-y-0.5">
                  {report.cannot_calculate.slice(0, 12).map((c) => (
                    <li key={c} className="text-2xs text-content-muted">· {c}</li>
                  ))}
                </ul>
              </CardContent>
            </Card>
          ) : null}
        </>
      ) : null}

      {!report && !loading && !error ? (
        <Card>
          <CardContent className="p-0">
            <EmptyState
              icon={LineChart}
              title="Enter a symbol to analyse"
              description="Every reading is computed from real end-of-day history at the moment you ask. Nothing on this page is pre-populated."
            />
          </CardContent>
        </Card>
      ) : null}
    </div>
  )
}
