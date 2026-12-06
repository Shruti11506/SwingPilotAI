import { useEffect, useRef, useState, type FormEvent } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Brain, RefreshCw, Search, SlidersHorizontal } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from '@/components/ui/card'
import { TabBar } from '@/components/ui/tabs'
import { EmptyState } from '@/components/states/empty-state'
import { ErrorState } from '@/components/states/error-state'
import { LoadingState } from '@/components/states/loading-state'
import { BudgetPanel } from '@/components/decision/BudgetPanel'
import { CriticPanel } from '@/components/decision/CriticPanel'
import { DecisionBanner } from '@/components/decision/DecisionBanner'
import { SignalGrid } from '@/components/decision/SignalGrid'
import { TradePlanCard } from '@/components/decision/TradePlanCard'
import { api, ApiError } from '@/lib/api'
import { cn } from '@/lib/utils'
import type {
  Critic,
  Fusion,
  Preferences,
  RiskPreference,
  SetupClassification,
  TradePlan,
} from '@/types/decision'

const TABS = ['Decision', 'Signals', 'Setups', 'Plan & risk', 'Critic'] as const
type Tab = (typeof TABS)[number]
const TAB_ITEMS = TABS.map((name) => ({ id: name, label: name }))

const RISK_LABELS: Record<RiskPreference, string> = {
  low: 'Low risk',
  moderate: 'Moderate',
  high: 'Higher risk',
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

export default function TradeAnalysis() {
  const [input, setInput] = useState('')
  const [symbol, setSymbol] = useState<string | null>(null)
  const [capital, setCapital] = useState('')
  const [risk, setRisk] = useState<RiskPreference>('moderate')
  const [tab, setTab] = useState<Tab>('Decision')
  const [refreshToken, setRefreshToken] = useState(0)
  const forceRefresh = useRef(false)

  const [searchParams, setSearchParams] = useSearchParams()

  // Auto-analyse if navigated here with ?symbol=X
  useEffect(() => {
    const sym = searchParams.get('symbol')
    if (sym) {
      const upper = sym.toUpperCase()
      setInput(upper)
      setSymbol(upper)
      setSearchParams({}, { replace: true })
    }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const [plan, setPlan] = useState<TradePlan | null>(null)
  const [fusion, setFusion] = useState<Fusion | null>(null)
  const [setups, setSetups] = useState<SetupClassification | null>(null)
  const [critic, setCritic] = useState<Critic | null>(null)
  const [planError, setPlanError] = useState<string | null>(null)
  const [sideErrors, setSideErrors] = useState<string[]>([])
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    if (!symbol) return
    let cancelled = false
    setLoading(true)
    const refresh = forceRefresh.current
    forceRefresh.current = false

    const preferences: Preferences = {
      risk_preference: risk,
      capital: capital ? Number(capital) : null,
    }

    Promise.allSettled([
      api.tradePlan(symbol, preferences, refresh),
      api.tradeSignals(symbol),
      api.tradeSetup(symbol),
      api.tradeCritic(symbol),
    ])
      .then(([planned, fused, classified, challenged]) => {
        if (cancelled) return
        setPlan(planned.status === 'fulfilled' ? planned.value : null)
        setPlanError(
          planned.status === 'rejected'
            ? planned.reason instanceof ApiError
              ? planned.reason.message
              : String(planned.reason)
            : null,
        )
        setFusion(fused.status === 'fulfilled' ? fused.value : null)
        setSetups(classified.status === 'fulfilled' ? classified.value : null)
        setCritic(challenged.status === 'fulfilled' ? challenged.value : null)
        setSideErrors(
          [fused, classified, challenged]
            .filter((r): r is PromiseRejectedResult => r.status === 'rejected')
            .map((r) =>
              r.reason instanceof ApiError ? r.reason.message : String(r.reason),
            ),
        )
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [symbol, risk, capital, refreshToken])

  function submit(event: FormEvent) {
    event.preventDefault()
    const next = input.trim().toUpperCase()
    if (!next) return
    setPlan(null)
    setFusion(null)
    setSetups(null)
    setCritic(null)
    setPlanError(null)
    setSymbol(next)
  }

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-content">Trade Analysis</h1>
          <p className="text-xs text-content-muted">
            One stock, evaluated end to end: signals, setup, conditional levels, risk, budget and
            the case against. Research, never an instruction to trade.
          </p>
        </div>
        <Button
          type="button"
          disabled={!symbol || loading}
          onClick={() => {
            forceRefresh.current = true
            setRefreshToken((n) => n + 1)
          }}
          title="Bypass the cache and re-evaluate"
        >
          <RefreshCw className={cn('h-3.5 w-3.5', loading && 'animate-spin')} aria-hidden />
          Refresh
        </Button>
      </header>

      <Card>
        <CardContent>
          <form onSubmit={submit} className="flex flex-wrap gap-2">
            <div className="relative min-w-[220px] flex-1">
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
            <div className="relative w-[150px]">
              <span className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-xs text-content-faint">
                ₹
              </span>
              <input
                value={capital}
                onChange={(e) => setCapital(e.target.value.replace(/[^0-9.]/g, ''))}
                placeholder="Capital (optional)"
                aria-label="Available capital in rupees"
                inputMode="decimal"
                className="h-9 w-full rounded-md border border-line bg-surface pl-6 pr-2 text-xs"
              />
            </div>
            <div className="flex items-center gap-0.5 rounded-md border border-line bg-surface p-0.5">
              {(['low', 'moderate', 'high'] as const).map((level) => (
                <button
                  key={level}
                  type="button"
                  onClick={() => setRisk(level)}
                  aria-pressed={risk === level}
                  className={cn(
                    'tab-pill px-2 py-1 text-2xs',
                    risk === level ? 'tab-pill-active' : 'tab-pill-idle',
                  )}
                >
                  {RISK_LABELS[level]}
                </button>
              ))}
            </div>
            <Button type="submit" variant="primary" disabled={loading}>
              {loading ? 'Evaluating…' : 'Evaluate'}
            </Button>
          </form>
        </CardContent>
        {symbol ? (
          <CardFooter>
            <SlidersHorizontal className="mr-1 inline h-3 w-3 align-[-2px]" aria-hidden />
            Risk preference sets the risk/reward threshold a plan must clear. Capital is optional
            and only drives feasibility; position sizing to a risk budget arrives in Phase 7.
          </CardFooter>
        ) : null}
      </Card>

      {!symbol ? (
        <EmptyState
          icon={Brain}
          title="Enter a symbol to evaluate a trade"
          description="Ten signals fused with documented weights, named setups with their lifecycle status, conditional entry, stop and targets with deterministic risk/reward, budget scenarios, and an independent critic that can reject the trade outright."
        />
      ) : loading && !plan ? (
        <LoadingState message={`Evaluating ${symbol}`} />
      ) : planError && !plan ? (
        <ErrorState
          title={`No decision could be produced for ${symbol}`}
          detail={planError}
          hint="Check the symbol, then confirm the backend is running and the data provider is reachable."
          onRetry={() => setRefreshToken((n) => n + 1)}
        />
      ) : plan ? (
        <>
          <DecisionBanner
            decision={plan.decision}
            definition={plan.decision_definition}
            rationale={plan.decision_rationale}
            actionable={plan.actionable_now}
            criticVerdict={plan.critic_verdict}
            opportunityScore={plan.opportunity_score}
            notice={plan.notice}
          />

          {sideErrors.length ? (
            <p className="rounded-md border border-caution/30 bg-caution/5 px-2.5 py-2 text-2xs leading-relaxed text-content-muted">
              {sideErrors.length} supporting panel(s) failed to load: {sideErrors.join('; ')}. The
              decision above is unaffected.
            </p>
          ) : null}

          <TabBar tabs={TAB_ITEMS} active={tab} onChange={setTab} ariaLabel="Trade analysis sections" />

          {tab === 'Decision' ? (
            <div className="space-y-4">
              <Card>
                <CardHeader>
                  <CardTitle>{plan.name ?? plan.symbol}</CardTitle>
                  <div className="flex flex-wrap items-center gap-1.5">
                    <Badge variant="accent">{plan.symbol}</Badge>
                    <Badge variant="outline">{plan.exchange}</Badge>
                    {plan.sector ? <Badge variant="neutral">{plan.sector}</Badge> : null}
                    {plan.as_of ? <Badge variant="outline">as of {plan.as_of}</Badge> : null}
                  </div>
                </CardHeader>
                <CardContent className="space-y-3">
                  <div className="grid gap-2 sm:grid-cols-3">
                    <div className="rounded-md border border-line bg-surface p-2.5">
                      <div className="label-eyebrow">Market regime</div>
                      <p className="mt-0.5 text-xs text-content">{plan.market_regime}</p>
                    </div>
                    <div className="rounded-md border border-line bg-surface p-2.5">
                      <div className="label-eyebrow">Fundamentals</div>
                      <p className="mt-0.5 text-2xs leading-relaxed text-content">
                        {plan.fundamental_assessment}
                      </p>
                    </div>
                    <div className="rounded-md border border-line bg-surface p-2.5">
                      <div className="label-eyebrow">News</div>
                      <p className="mt-0.5 text-2xs leading-relaxed text-content">
                        {plan.news_assessment}
                      </p>
                    </div>
                  </div>

                  <div className="grid gap-3 sm:grid-cols-2">
                    <Bullets
                      title="Why it is worth considering"
                      items={plan.why_worth_considering}
                      tone="text-bull"
                    />
                    <Bullets title="Why it might fail" items={plan.why_it_might_fail} tone="text-bear" />
                    <Bullets title="What must happen next" items={plan.what_must_happen_next} />
                    <Bullets title="Event risks" items={plan.event_risks} tone="text-caution" />
                  </div>

                  {plan.ai_summary ? (
                    <div className="rounded-md border border-line bg-surface-raised/50 p-2.5">
                      <div className="label-eyebrow">Written summary</div>
                      <p className="mt-1 text-2xs leading-relaxed text-content-muted">
                        {plan.ai_summary}
                      </p>
                    </div>
                  ) : null}
                  <p className="text-2xs text-content-faint">{plan.ai_status}</p>
                </CardContent>
              </Card>

              {plan.data_limitations.length || plan.missing_information.length ? (
                <Card>
                  <CardHeader>
                    <CardTitle>Data behind this decision</CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-3">
                    <Bullets title="Data limitations" items={plan.data_limitations} tone="text-caution" />
                    <Bullets title="Not measured" items={plan.missing_information} />
                  </CardContent>
                </Card>
              ) : null}
            </div>
          ) : null}

          {tab === 'Signals' ? (
            <Card>
              <CardHeader>
                <CardTitle>Signal fusion</CardTitle>
                {plan.fused_signal !== null ? (
                  <Badge variant="outline">
                    {plan.fused_signal > 0 ? '+' : ''}
                    {plan.fused_signal.toFixed(1)} weight of evidence
                  </Badge>
                ) : null}
              </CardHeader>
              <CardContent>
                {fusion ? (
                  <SignalGrid fusion={fusion} />
                ) : (
                  <p className="text-2xs leading-relaxed text-content-faint">
                    The signal breakdown could not be loaded. The decision above already accounts
                    for it.
                  </p>
                )}
              </CardContent>
            </Card>
          ) : null}

          {tab === 'Setups' ? (
            <Card>
              <CardHeader>
                <CardTitle>Setups identified</CardTitle>
                {setups ? <Badge variant="outline">{setups.setups.length} found</Badge> : null}
              </CardHeader>
              <CardContent className="space-y-2">
                {setups ? (
                  <>
                    <p className="text-2xs leading-relaxed text-content-muted">{setups.conclusion}</p>
                    {setups.setups.map((setup) => (
                      <div key={setup.key} className="rounded-md border border-line bg-surface p-2.5">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="text-xs font-medium text-content">{setup.name}</span>
                          <Badge
                            variant={
                              setup.actionable
                                ? 'bull'
                                : setup.status === 'FAILED' ||
                                    setup.status === 'INVALIDATED' ||
                                    setup.status === 'EXPIRED'
                                  ? 'bear'
                                  : 'caution'
                            }
                          >
                            {setup.status}
                          </Badge>
                          <Badge variant="outline">{setup.quality} quality</Badge>
                        </div>
                        <p className="mt-1 text-2xs leading-relaxed text-content-muted">
                          {setup.status_meaning}
                        </p>
                        {setup.entry_trigger ? (
                          <p className="mt-1 text-2xs leading-relaxed text-content">
                            Trigger: {setup.entry_trigger}
                          </p>
                        ) : null}
                        {setup.evidence.length ? (
                          <ul className="mt-1 space-y-0.5">
                            {setup.evidence.map((item) => (
                              <li key={item} className="text-2xs leading-relaxed text-content-faint">
                                · {item}
                              </li>
                            ))}
                          </ul>
                        ) : null}
                      </div>
                    ))}
                    {setups.reasons_none.length ? (
                      <Bullets title="Why no setup matched" items={setups.reasons_none} />
                    ) : null}
                  </>
                ) : (
                  <p className="text-2xs leading-relaxed text-content-faint">
                    The setup breakdown could not be loaded.
                  </p>
                )}
              </CardContent>
            </Card>
          ) : null}

          {tab === 'Plan & risk' ? (
            <div className="space-y-4">
              <Card>
                <CardHeader>
                  <CardTitle>Conditional trade plan</CardTitle>
                </CardHeader>
                <CardContent>
                  <TradePlanCard plan={plan} />
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle>Budget and scenarios</CardTitle>
                  {plan.budget?.feasible ? (
                    <Badge variant="outline">{plan.budget.shares} share(s)</Badge>
                  ) : null}
                </CardHeader>
                <CardContent>
                  {plan.budget ? (
                    <BudgetPanel budget={plan.budget} />
                  ) : (
                    <p className="text-2xs leading-relaxed text-content-faint">
                      Enter available capital above to see feasibility and scenarios. The levels
                      and the risk/reward do not depend on capital.
                    </p>
                  )}
                </CardContent>
              </Card>
            </div>
          ) : null}

          {tab === 'Critic' ? (
            <Card>
              <CardHeader>
                <CardTitle>The case against this trade</CardTitle>
                <Badge
                  variant={
                    plan.critic_verdict === 'PASS'
                      ? 'bull'
                      : plan.critic_verdict === 'CAUTION'
                        ? 'caution'
                        : 'bear'
                  }
                >
                  {plan.critic_verdict}
                </Badge>
              </CardHeader>
              <CardContent>
                {critic ? (
                  <CriticPanel critic={critic} />
                ) : (
                  <div className="space-y-2">
                    <p className="text-xs leading-relaxed text-content">{plan.counter_thesis}</p>
                    <Bullets title="Major concerns" items={plan.major_concerns} tone="text-bear" />
                    <Bullets title="Failure scenarios" items={plan.failure_scenarios} />
                  </div>
                )}
              </CardContent>
            </Card>
          ) : null}
        </>
      ) : null}
    </div>
  )
}
