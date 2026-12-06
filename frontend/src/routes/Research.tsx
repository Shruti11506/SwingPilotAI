import { useSearchParams } from 'react-router-dom'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Database, RefreshCw, Search } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from '@/components/ui/card'
import { TabBar } from '@/components/ui/tabs'
import { EmptyState } from '@/components/states/empty-state'
import { ErrorState } from '@/components/states/error-state'
import { LoadingState } from '@/components/states/loading-state'
import { CombinedPanel } from '@/components/research/CombinedPanel'
import { EventsTimeline } from '@/components/research/EventsTimeline'
import { MetricGrid } from '@/components/research/MetricGrid'
import { NewsPanel } from '@/components/research/NewsPanel'
import { QualityBreakdown } from '@/components/research/QualityBreakdown'
import { RedFlagList } from '@/components/research/RedFlagList'
import { SeriesChart, compact } from '@/components/research/SeriesChart'
import { ValuationPanel } from '@/components/research/ValuationPanel'
import { api, ApiError } from '@/lib/api'
import { cn } from '@/lib/utils'
import type {
  MetricsBundle,
  NewsFeed,
  PeriodKind,
  ResearchReport,
  Trends,
} from '@/types/research'

const TABS = ['Overview', 'Financials', 'Valuation', 'News & events', 'Combined', 'Sources'] as const
type Tab = (typeof TABS)[number]
const TAB_ITEMS = TABS.map((name) => ({ id: name, label: name }))

/** Each box is a separate request, so one failure never blanks the others. */
interface Loaded {
  report: ResearchReport | null
  reportError: string | null
  metrics: MetricsBundle | null
  metricsError: string | null
  trends: Trends | null
  trendsError: string | null
  news: NewsFeed | null
  newsError: string | null
}

const EMPTY: Loaded = {
  report: null, reportError: null,
  metrics: null, metricsError: null,
  trends: null, trendsError: null,
  news: null, newsError: null,
}

function reason(result: PromiseSettledResult<unknown>): string | null {
  if (result.status === 'fulfilled') return null
  const err = result.reason
  return err instanceof ApiError ? err.message : String(err)
}

function Bullets({ title, items, tone }: { title: string; items: string[]; tone?: string }) {
  if (!items.length) return null
  return (
    <div>
      <div className={cn('label-eyebrow', tone)}>{title}</div>
      <ul className="mt-1 space-y-0.5">
        {items.map((item) => (
          <li key={item} className="text-2xs leading-relaxed text-content-muted">· {item}</li>
        ))}
      </ul>
    </div>
  )
}

function PanelError({ detail, what }: { detail: string; what: string }) {
  return (
    <div className="rounded-md border border-bear/25 bg-bear/5 p-2.5">
      <p className="text-2xs leading-relaxed text-content-muted">
        {what} could not be retrieved — {detail}. Nothing is shown in its place.
      </p>
    </div>
  )
}

export default function Research() {
  const [searchParams, setSearchParams] = useSearchParams()

  // Auto-search if navigated here with ?symbol=X
  useEffect(() => {
    const sym = searchParams.get('symbol')
    if (sym) {
      const upper = sym.toUpperCase()
      setInput(upper)
      setSymbol(upper)
      setSearchParams({}, { replace: true })
    }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const [input, setInput] = useState('')
  const [symbol, setSymbol] = useState<string | null>(null)
  const [kind, setKind] = useState<PeriodKind>('annual')
  const [refreshToken, setRefreshToken] = useState(0)
  // A ref, not state: putting it in the dependency list would clear it and run
  // the whole effect a second time with refresh=false - a silent double fetch.
  const forceRefresh = useRef(false)
  const [tab, setTab] = useState<Tab>('Overview')
  const [state, setState] = useState<Loaded>(EMPTY)
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    if (!symbol) return
    let cancelled = false
    setLoading(true)
    const refresh = forceRefresh.current
    forceRefresh.current = false

    Promise.allSettled([
      api.researchReport(symbol, kind, refresh),
      api.fundamentalMetrics(symbol, kind, refresh),
      api.financialTrends(symbol, kind),
      api.companyNews(symbol, refresh),
    ])
      .then(([report, metrics, trends, news]) => {
        if (cancelled) return
        setState({
          report: report.status === 'fulfilled' ? report.value : null,
          reportError: reason(report),
          metrics: metrics.status === 'fulfilled' ? metrics.value : null,
          metricsError: reason(metrics),
          trends: trends.status === 'fulfilled' ? trends.value : null,
          trendsError: reason(trends),
          news: news.status === 'fulfilled' ? news.value : null,
          newsError: reason(news),
        })
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [symbol, kind, refreshToken])

  function submit(event: FormEvent) {
    event.preventDefault()
    const next = input.trim().toUpperCase()
    if (!next) return
    setState(EMPTY)
    setSymbol(next)
  }

  const { report, metrics, trends, news } = state
  const everythingFailed =
    symbol !== null &&
    !loading &&
    state.reportError !== null &&
    state.metricsError !== null &&
    state.trendsError !== null &&
    state.newsError !== null

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-content">Fundamental &amp; News</h1>
          <p className="text-xs text-content-muted">
            Company research from retrieved financials, news and corporate events. Research, not
            a trade recommendation.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <div className="flex items-center gap-0.5 rounded-md border border-line bg-surface p-0.5">
            {(['annual', 'quarterly'] as const).map((k) => (
              <button
                key={k}
                type="button"
                onClick={() => setKind(k)}
                aria-pressed={kind === k}
                className={cn(
                  'tab-pill px-2.5 py-1 text-2xs capitalize',
                  kind === k ? 'tab-pill-active' : 'tab-pill-idle',
                )}
              >
                {k}
              </button>
            ))}
          </div>
          <Button
            type="button"
            variant="default"
            size="md"
            disabled={!symbol || loading}
            onClick={() => {
              forceRefresh.current = true
              setRefreshToken((n) => n + 1)
            }}
            title="Bypass the cache and fetch again"
          >
            <RefreshCw className={cn('h-3.5 w-3.5', loading && 'animate-spin')} aria-hidden />
            Refresh
          </Button>
        </div>
      </header>

      <Card>
        <CardContent>
          <form onSubmit={submit} className="flex gap-2">
            <div className="relative flex-1">
              <Search
                className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-content-faint"
                aria-hidden
              />
              <input
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="NSE symbol, for example RELIANCE or TCS"
                aria-label="Stock symbol"
                className="h-9 w-full rounded-md border border-line bg-surface pl-8 pr-3 text-xs"
              />
            </div>
            <Button type="submit" variant="primary" disabled={loading}>
              {loading ? 'Researching…' : 'Research'}
            </Button>
          </form>
        </CardContent>
        {symbol ? (
          <CardFooter>
            Statements, news and events are fetched per symbol and cached. Figures are the
            provider&apos;s last reported periods, never a forecast.
          </CardFooter>
        ) : null}
      </Card>

      {!symbol ? (
        <EmptyState
          icon={Database}
          title="Enter a symbol to research a company"
          description="Financial statements, multi-period trends, a quality score, red flags, valuation, grouped news and dated corporate events — each labelled with its source and what could not be retrieved."
        />
      ) : loading && !report && !metrics && !news ? (
        <LoadingState message={`Researching ${symbol}`} />
      ) : everythingFailed ? (
        <ErrorState
          title={`Nothing could be retrieved for ${symbol}`}
          detail={state.reportError ?? undefined}
          hint="Check the symbol, then confirm the backend is running and the data provider is reachable."
          onRetry={() => setRefreshToken((n) => n + 1)}
        />
      ) : (
        <>
          <TabBar tabs={TAB_ITEMS} active={tab} onChange={setTab} ariaLabel="Research sections" />

          {tab === 'Overview' ? (
            <div className="space-y-4">
              <Card>
                <CardHeader>
                  <CardTitle>{report?.company.name ?? symbol}</CardTitle>
                  <div className="flex flex-wrap items-center gap-1.5">
                    <Badge variant="accent">{symbol}</Badge>
                    {report?.company.exchange ? (
                      <Badge variant="outline">{report.company.exchange}</Badge>
                    ) : null}
                    {report?.company.sector ? <Badge variant="neutral">{report.company.sector}</Badge> : null}
                    {report && report.company.market_cap !== null ? (
                      <Badge variant="outline">₹{compact(report.company.market_cap)}</Badge>
                    ) : null}
                  </div>
                </CardHeader>
                <CardContent className="space-y-3">
                  {state.reportError ? (
                    <PanelError detail={state.reportError} what="The research report" />
                  ) : report ? (
                    <>
                      {report.company.industry ? (
                        <p className="text-2xs text-content-faint">{report.company.industry}</p>
                      ) : null}
                      <p className="text-xs leading-relaxed text-content-muted">
                        {report.conclusion.overall_assessment}
                      </p>
                      <div className="grid gap-3 sm:grid-cols-2">
                        <Bullets title="Strengths" items={report.conclusion.strengths} tone="text-bull" />
                        <Bullets title="Weaknesses" items={report.conclusion.weaknesses} tone="text-bear" />
                        <Bullets title="Risks" items={report.conclusion.risks} tone="text-caution" />
                        <Bullets title="Catalysts" items={report.conclusion.catalysts} />
                        <Bullets
                          title="Needs further investigation"
                          items={report.conclusion.needs_investigation}
                        />
                        <Bullets
                          title="Missing information"
                          items={report.conclusion.missing_information}
                        />
                      </div>
                      {report.conclusion.ai_summary ? (
                        <div className="rounded-md border border-line bg-surface-raised/50 p-2.5">
                          <div className="label-eyebrow">Written summary</div>
                          <p className="mt-1 text-2xs leading-relaxed text-content-muted">
                            {report.conclusion.ai_summary}
                          </p>
                          <p className="mt-1 text-2xs text-content-faint">{report.conclusion.ai_status}</p>
                        </div>
                      ) : (
                        <p className="text-2xs text-content-faint">{report.conclusion.ai_status}</p>
                      )}
                    </>
                  ) : null}
                </CardContent>
                {report ? <CardFooter>{report.notice}</CardFooter> : null}
              </Card>

              {report?.quality ? (
                <Card>
                  <CardHeader>
                    <CardTitle>Company quality</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <QualityBreakdown quality={report.quality} />
                  </CardContent>
                </Card>
              ) : null}

              {report?.red_flags ? (
                <Card>
                  <CardHeader>
                    <CardTitle>Financial red flags</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <RedFlagList redFlags={report.red_flags} />
                  </CardContent>
                </Card>
              ) : null}
            </div>
          ) : null}

          {tab === 'Financials' ? (
            <div className="space-y-4">
              {state.metricsError ? (
                <PanelError detail={state.metricsError} what="Financial statements" />
              ) : metrics?.unavailable_reason ? (
                <EmptyState
                  title="No statements retrieved"
                  description={metrics.unavailable_reason}
                />
              ) : metrics ? (
                <>
                  <Card>
                    <CardHeader>
                      <CardTitle>Latest reported period</CardTitle>
                      <div className="flex flex-wrap items-center gap-1.5">
                        {metrics.period ? <Badge variant="accent">{metrics.period}</Badge> : null}
                        <Badge variant="outline">{metrics.kind}</Badge>
                        <Badge variant="outline">{metrics.source}</Badge>
                      </div>
                    </CardHeader>
                    <CardContent className="space-y-4">
                      <div>
                        <div className="label-eyebrow mb-1.5">Scale</div>
                        <MetricGrid
                          metrics={metrics.metrics}
                          keys={['revenue', 'operating_income', 'net_income', 'ebitda']}
                        />
                      </div>
                      <div>
                        <div className="label-eyebrow mb-1.5">Growth</div>
                        <MetricGrid
                          metrics={metrics.growth}
                          keys={[
                            'revenue_growth',
                            'net_income_growth',
                            'operating_income_growth',
                            'eps_diluted_growth',
                          ]}
                        />
                      </div>
                      <div>
                        <div className="label-eyebrow mb-1.5">Margins and returns</div>
                        <MetricGrid
                          metrics={metrics.metrics}
                          keys={['operating_margin', 'net_margin', 'roe', 'roce']}
                        />
                      </div>
                      <div>
                        <div className="label-eyebrow mb-1.5">Debt and cash</div>
                        <MetricGrid
                          metrics={metrics.metrics}
                          keys={[
                            'debt_to_equity',
                            'interest_coverage',
                            'net_debt',
                            'cash_conversion',
                            'operating_cash_flow',
                            'free_cash_flow',
                            'total_debt',
                            'cash',
                          ]}
                        />
                      </div>
                    </CardContent>
                    {metrics.coverage_note ? <CardFooter>{metrics.coverage_note}</CardFooter> : null}
                  </Card>

                  <div className="grid gap-3 lg:grid-cols-2">
                    <SeriesChart
                      title="Revenue and net profit"
                      bars={[
                        { label: 'Revenue', points: metrics.statement_series.revenue ?? [], tone: 'accent' },
                        { label: 'Net profit', points: metrics.statement_series.net_income ?? [], tone: 'bull' },
                      ]}
                      formatter={compact}
                    />
                    <SeriesChart
                      title="Margins"
                      bars={[
                        {
                          label: 'Operating margin',
                          points: metrics.ratio_series.operating_margin ?? [],
                          tone: 'accent',
                        },
                        { label: 'Net margin', points: metrics.ratio_series.net_margin ?? [], tone: 'bull' },
                      ]}
                      unit="%"
                      formatter={(v) => `${v.toFixed(0)}%`}
                    />
                    <SeriesChart
                      title="Operating cash flow against net profit"
                      bars={[
                        {
                          label: 'Operating cash flow',
                          points: metrics.statement_series.operating_cash_flow ?? [],
                          tone: 'accent',
                        },
                        { label: 'Net profit', points: metrics.statement_series.net_income ?? [], tone: 'bull' },
                      ]}
                      formatter={compact}
                    />
                    <SeriesChart
                      title="Debt against equity"
                      bars={[
                        { label: 'Total debt', points: metrics.statement_series.total_debt ?? [], tone: 'bear' },
                        { label: 'Equity', points: metrics.statement_series.equity ?? [], tone: 'accent' },
                      ]}
                      line={{ label: 'D/E', points: metrics.ratio_series.debt_to_equity ?? [] }}
                      lineUnit="x"
                      formatter={compact}
                    />
                    <SeriesChart
                      title="Return on equity and capital employed"
                      bars={[
                        { label: 'ROE', points: metrics.ratio_series.roe ?? [], tone: 'accent' },
                        { label: 'ROCE', points: metrics.ratio_series.roce ?? [], tone: 'bull' },
                      ]}
                      unit="%"
                      formatter={(v) => `${v.toFixed(0)}%`}
                    />
                    <SeriesChart
                      title="EPS"
                      bars={[
                        { label: 'EPS (diluted)', points: metrics.statement_series.eps_diluted ?? [], tone: 'accent' },
                      ]}
                      formatter={(v) => v.toFixed(1)}
                    />
                  </div>
                </>
              ) : null}

              <Card>
                <CardHeader>
                  <CardTitle>Multi-period trends</CardTitle>
                  {trends ? <Badge variant="outline">{trends.findings.length} findings</Badge> : null}
                </CardHeader>
                <CardContent className="space-y-2">
                  {state.trendsError ? (
                    <PanelError detail={state.trendsError} what="Trend analysis" />
                  ) : trends ? (
                    <>
                      <p className="text-2xs leading-relaxed text-content-muted">{trends.narrative}</p>
                      {trends.findings.map((finding) => (
                        <div key={finding.key} className="rounded-md border border-line bg-surface p-2.5">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <span className="text-xs font-medium text-content">{finding.label}</span>
                            <Badge
                              variant={
                                finding.direction.includes('improv') || finding.direction.includes('ris')
                                  ? 'bull'
                                  : finding.direction.includes('declin') || finding.direction.includes('deterior')
                                    ? 'bear'
                                    : 'neutral'
                              }
                            >
                              {finding.direction}
                            </Badge>
                            {finding.strength ? <Badge variant="outline">{finding.strength}</Badge> : null}
                            <Badge variant="outline">{finding.periods_used} periods</Badge>
                            <Badge variant={finding.confidence === 'low' ? 'caution' : 'outline'}>
                              {finding.confidence} confidence
                            </Badge>
                          </div>
                          <p className="mt-1 text-2xs leading-relaxed text-content-muted">
                            {finding.explanation}
                          </p>
                        </div>
                      ))}
                      {trends.coverage_note ? (
                        <p className="text-2xs leading-relaxed text-content-faint">{trends.coverage_note}</p>
                      ) : null}
                    </>
                  ) : null}
                </CardContent>
              </Card>
            </div>
          ) : null}

          {tab === 'Valuation' ? (
            <Card>
              <CardHeader>
                <CardTitle>Valuation</CardTitle>
              </CardHeader>
              <CardContent>
                {state.reportError ? (
                  <PanelError detail={state.reportError} what="Valuation" />
                ) : report?.valuation ? (
                  <ValuationPanel valuation={report.valuation} />
                ) : (
                  <p className="text-2xs leading-relaxed text-content-faint">
                    No valuation could be assembled — the provider returned neither a price
                    multiple nor the earnings needed to compute one.
                  </p>
                )}
              </CardContent>
            </Card>
          ) : null}

          {tab === 'News & events' ? (
            <div className="space-y-4">
              <Card>
                <CardHeader>
                  <CardTitle>Company news</CardTitle>
                </CardHeader>
                <CardContent>
                  {state.newsError ? (
                    <PanelError detail={state.newsError} what="News" />
                  ) : news ? (
                    <NewsPanel feed={news} />
                  ) : null}
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle>Corporate events</CardTitle>
                </CardHeader>
                <CardContent>
                  {report?.events ? (
                    <EventsTimeline events={report.events} />
                  ) : state.reportError ? (
                    <PanelError detail={state.reportError} what="Corporate events" />
                  ) : (
                    <p className="text-2xs leading-relaxed text-content-faint">
                      No event feed was returned for this symbol.
                    </p>
                  )}
                </CardContent>
              </Card>
            </div>
          ) : null}

          {tab === 'Combined' ? (
            <Card>
              <CardHeader>
                <CardTitle>Technical, fundamental and news together</CardTitle>
              </CardHeader>
              <CardContent>
                {report?.combined ? (
                  <CombinedPanel combined={report.combined} />
                ) : state.reportError ? (
                  <PanelError detail={state.reportError} what="The combined view" />
                ) : (
                  <p className="text-2xs leading-relaxed text-content-faint">
                    The combined view needs at least one of the three inputs; none was available.
                  </p>
                )}
              </CardContent>
            </Card>
          ) : null}

          {tab === 'Sources' ? (
            <div className="space-y-4">
              <Card>
                <CardHeader>
                  <CardTitle>Data quality and provenance</CardTitle>
                  {report ? <Badge variant="outline">{report.data_quality.verdict}</Badge> : null}
                </CardHeader>
                <CardContent className="space-y-3">
                  {state.reportError ? (
                    <PanelError detail={state.reportError} what="Provenance" />
                  ) : report ? (
                    <>
                      <p className="text-2xs leading-relaxed text-content-muted">
                        {report.data_quality.detail}
                      </p>
                      <div>
                        <div className="label-eyebrow">Sources used</div>
                        <div className="mt-1 flex flex-wrap gap-1.5">
                          {report.data_quality.sources.map((source) => (
                            <Badge key={source} variant="neutral">{source}</Badge>
                          ))}
                        </div>
                      </div>
                      {Object.keys(report.data_quality.freshness).length ? (
                        <div>
                          <div className="label-eyebrow">Freshness</div>
                          <ul className="mt-1 space-y-0.5">
                            {Object.entries(report.data_quality.freshness).map(([key, value]) => (
                              <li key={key} className="text-2xs leading-relaxed text-content-muted">
                                <span className="text-content">{key}</span> — {value}
                              </li>
                            ))}
                          </ul>
                        </div>
                      ) : null}
                      {report.data_quality.coverage_notes.length ? (
                        <Bullets title="Coverage notes" items={report.data_quality.coverage_notes} />
                      ) : null}
                      {Object.keys(report.data_quality.unsupported).length ? (
                        <div>
                          <div className="label-eyebrow">Not available from any configured source</div>
                          <ul className="mt-1 space-y-0.5">
                            {Object.entries(report.data_quality.unsupported).map(([key, note]) => (
                              <li key={key} className="text-2xs leading-relaxed text-content-faint">
                                <span className="text-content-muted">{key}</span> — {note}
                              </li>
                            ))}
                          </ul>
                        </div>
                      ) : null}
                      {Object.keys(report.data_quality.provider_errors).length ? (
                        <div>
                          <div className="label-eyebrow text-caution">Provider errors</div>
                          <ul className="mt-1 space-y-0.5">
                            {Object.entries(report.data_quality.provider_errors).map(([key, note]) => (
                              <li key={key} className="text-2xs leading-relaxed text-content-muted">
                                {key} — {note}
                              </li>
                            ))}
                          </ul>
                        </div>
                      ) : null}
                    </>
                  ) : null}
                </CardContent>
              </Card>

              {report?.holdings ? (
                <Card>
                  <CardHeader>
                    <CardTitle>Holdings</CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-2">
                    <div className="grid gap-2 grid-cols-2">
                      <div className="rounded-md border border-line bg-surface p-2.5">
                        <div className="label-eyebrow">Institutions</div>
                        <div className="tabular mt-0.5 text-sm font-medium text-content">
                          {report.holdings.institutions_pct === null
                            ? '—'
                            : `${report.holdings.institutions_pct.toFixed(2)}%`}
                        </div>
                      </div>
                      <div className="rounded-md border border-line bg-surface p-2.5">
                        <div className="label-eyebrow">Insiders (provider definition)</div>
                        <div className="tabular mt-0.5 text-sm font-medium text-content">
                          {report.holdings.insiders_pct === null
                            ? '—'
                            : `${report.holdings.insiders_pct.toFixed(2)}%`}
                        </div>
                      </div>
                    </div>
                    {report.holdings.notes.map((note) => (
                      <p key={note} className="text-2xs leading-relaxed text-content-muted">{note}</p>
                    ))}
                    {report.holdings.unsupported.length ? (
                      <Bullets title="Not retrievable" items={report.holdings.unsupported} />
                    ) : null}
                  </CardContent>
                </Card>
              ) : null}

              {report ? (
                <Card>
                  <CardHeader>
                    <CardTitle>Risk register</CardTitle>
                    <Badge variant="outline">{report.risks.total} risks noted</Badge>
                  </CardHeader>
                  <CardContent className="grid gap-3 sm:grid-cols-2">
                    <Bullets title="Financial" items={report.risks.financial} tone="text-bear" />
                    <Bullets title="Valuation" items={report.risks.valuation} tone="text-caution" />
                    <Bullets title="Technical" items={report.risks.technical} />
                    <Bullets title="News" items={report.risks.news} />
                    <Bullets title="Missing data (not a company risk)" items={report.risks.data} />
                  </CardContent>
                </Card>
              ) : null}
            </div>
          ) : null}
        </>
      )}
    </div>
  )
}
