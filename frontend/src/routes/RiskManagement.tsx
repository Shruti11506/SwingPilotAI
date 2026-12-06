import { useSearchParams } from 'react-router-dom'
import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Calculator, RefreshCw, Search, ShieldCheck, Wallet } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from '@/components/ui/card'
import { TabBar } from '@/components/ui/tabs'
import { EmptyState } from '@/components/states/empty-state'
import { ErrorState } from '@/components/states/error-state'
import { LoadingState } from '@/components/states/loading-state'
import { PortfolioOverview } from '@/components/risk/PortfolioOverview'
import { ProfileSettings } from '@/components/risk/ProfileSettings'
import { SizingResult, StressLadder } from '@/components/risk/SizingCalculator'
import { VerdictBadge } from '@/components/risk/VerdictBadge'
import { api, ApiError } from '@/lib/api'
import { cn } from '@/lib/utils'
import type {
  Drawdown,
  LossLimit,
  PortfolioRisk,
  PositionSizing,
  ProposalInput,
  RiskAssessment,
  RiskProfile,
  RiskProfileUpdate,
} from '@/types/risk'

const TABS = ['Assess a trade', 'Portfolio', 'Sizing calculator', 'Risk profile'] as const
type Tab = (typeof TABS)[number]
const TAB_ITEMS = TABS.map((name) => ({ id: name, label: name }))

function Checks({ assessment }: { assessment: RiskAssessment }) {
  return (
    <ul className="space-y-1">
      {assessment.checks.map((check) => (
        <li key={check.key} className="flex items-start gap-1.5 text-2xs leading-relaxed">
          <span
            className={cn(
              'mt-1 h-1.5 w-1.5 shrink-0 rounded-full',
              check.passed ? 'bg-bull' : check.severity === 'blocking' ? 'bg-bear' : 'bg-caution',
            )}
            aria-hidden
          />
          <span className="text-content-muted">
            <span className="text-content">{check.label}:</span> {check.detail}
          </span>
        </li>
      ))}
    </ul>
  )
}

function AssessmentView({ assessment }: { assessment: RiskAssessment }) {
  return (
    <div className="space-y-4">
      <VerdictBadge
        verdict={assessment.verdict}
        meaning={assessment.verdict_meaning}
        explanation={assessment.explanation}
        phase6Decision={assessment.phase6_decision}
        notice={assessment.notice}
      />
      {assessment.blocking_reasons.length ? (
        <div className="rounded-md border border-bear/25 bg-bear/5 p-2.5">
          <div className="label-eyebrow text-bear">Why it was blocked</div>
          <ul className="mt-1 space-y-0.5">
            {assessment.blocking_reasons.map((r) => (
              <li key={r} className="text-2xs leading-relaxed text-content-muted">· {r}</li>
            ))}
          </ul>
        </div>
      ) : null}
      {assessment.warnings.length ? (
        <div className="rounded-md border border-caution/25 bg-caution/5 p-2.5">
          <div className="label-eyebrow text-caution">Caveats</div>
          <ul className="mt-1 space-y-0.5">
            {assessment.warnings.map((w) => (
              <li key={w} className="text-2xs leading-relaxed text-content-muted">· {w}</li>
            ))}
          </ul>
        </div>
      ) : null}
      {assessment.sizing && assessment.sizing.approved ? (
        <Card>
          <CardHeader>
            <CardTitle>Permitted size</CardTitle>
          </CardHeader>
          <CardContent>
            <SizingResult sizing={assessment.sizing} />
          </CardContent>
        </Card>
      ) : null}
      {assessment.stress ? (
        <Card>
          <CardHeader>
            <CardTitle>Stress scenarios</CardTitle>
          </CardHeader>
          <CardContent>
            <StressLadder assessment={assessment} />
          </CardContent>
        </Card>
      ) : null}
      <Card>
        <CardHeader>
          <CardTitle>Risk checks applied</CardTitle>
        </CardHeader>
        <CardContent>
          <Checks assessment={assessment} />
        </CardContent>
      </Card>
    </div>
  )
}

export default function RiskManagement() {
  const [searchParams, setSearchParams] = useSearchParams()

  // Auto-assess if navigated here with ?symbol=X
  useEffect(() => {
    const sym = searchParams.get('symbol')
    if (sym) {
      const upper = sym.toUpperCase()
      setSymbol(upper)
      setTab('Assess a trade')
      setSearchParams({}, { replace: true })
    }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const [tab, setTab] = useState<Tab>('Assess a trade')
  const [profile, setProfile] = useState<RiskProfile | null>(null)
  const [savingProfile, setSavingProfile] = useState(false)
  const [profileError, setProfileError] = useState<string | null>(null)

  // Assess-a-symbol
  const [symbol, setSymbol] = useState('')
  const [assessing, setAssessing] = useState(false)
  const [assessment, setAssessment] = useState<RiskAssessment | null>(null)
  const [assessError, setAssessError] = useState<string | null>(null)

  // Portfolio
  const [portfolio, setPortfolio] = useState<PortfolioRisk | null>(null)
  const [lossLimits, setLossLimits] = useState<LossLimit[] | null>(null)
  const [drawdown, setDrawdown] = useState<Drawdown | null>(null)
  const [portfolioLoading, setPortfolioLoading] = useState(false)

  // Sizing calculator
  const [calc, setCalc] = useState({ symbol: '', entry: '', stop: '', target1: '', rr: '', sector: '' })
  const [sizing, setSizing] = useState<PositionSizing | null>(null)
  const [calcAssessment, setCalcAssessment] = useState<RiskAssessment | null>(null)
  const [calcError, setCalcError] = useState<string | null>(null)
  const [calcLoading, setCalcLoading] = useState(false)

  const loadProfile = useCallback(() => {
    api
      .riskProfile()
      .then(setProfile)
      .catch((e) => setProfileError(e instanceof ApiError ? e.message : String(e)))
  }, [])

  useEffect(() => {
    loadProfile()
  }, [loadProfile])

  const loadPortfolio = useCallback(() => {
    setPortfolioLoading(true)
    Promise.allSettled([api.portfolioRisk(), api.lossLimits(), api.drawdown()])
      .then(([p, l, d]) => {
        setPortfolio(p.status === 'fulfilled' ? p.value : null)
        setLossLimits(l.status === 'fulfilled' ? l.value : null)
        setDrawdown(d.status === 'fulfilled' ? d.value : null)
      })
      .finally(() => setPortfolioLoading(false))
  }, [])

  useEffect(() => {
    if (tab === 'Portfolio' && !portfolio) loadPortfolio()
  }, [tab, portfolio, loadPortfolio])

  const applyProfile = (changes: RiskProfileUpdate) => {
    setSavingProfile(true)
    setProfileError(null)
    api
      .updateRiskProfile(changes)
      .then(setProfile)
      .catch((e) => setProfileError(e instanceof ApiError ? e.message : String(e)))
      .finally(() => setSavingProfile(false))
  }

  const assessSymbol = (event: FormEvent) => {
    event.preventDefault()
    const next = symbol.trim().toUpperCase()
    if (!next) return
    setAssessing(true)
    setAssessError(null)
    setAssessment(null)
    api
      .assessSymbol(next)
      .then(setAssessment)
      .catch((e) => setAssessError(e instanceof ApiError ? e.message : String(e)))
      .finally(() => setAssessing(false))
  }

  const runCalc = (event: FormEvent) => {
    event.preventDefault()
    const entry = Number(calc.entry)
    const stop = Number(calc.stop)
    if (!calc.symbol.trim() || !entry || !stop) return
    const proposal: ProposalInput = {
      symbol: calc.symbol.trim().toUpperCase(),
      entry_price: entry,
      stop_loss: stop,
      target1: calc.target1 ? Number(calc.target1) : null,
      sector: calc.sector.trim() || null,
      risk_reward: calc.rr ? Number(calc.rr) : null,
    }
    setCalcLoading(true)
    setCalcError(null)
    Promise.all([api.sizePosition(proposal), api.assessTrade(proposal)])
      .then(([s, a]) => {
        setSizing(s)
        setCalcAssessment(a)
      })
      .catch((e) => setCalcError(e instanceof ApiError ? e.message : String(e)))
      .finally(() => setCalcLoading(false))
  }

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-content">Risk Management</h1>
          <p className="text-xs text-content-muted">
            Position sizing, portfolio risk and loss controls. Risk has final authority over a
            Phase 6 decision — approval is not a prediction of profit.
          </p>
        </div>
        {profile ? (
          <Badge variant="outline">{profile.preset} profile · ₹{profile.total_capital.toLocaleString('en-IN')}</Badge>
        ) : null}
      </header>

      <TabBar tabs={TAB_ITEMS} active={tab} onChange={setTab} ariaLabel="Risk management sections" />

      {tab === 'Assess a trade' ? (
        <div className="space-y-4">
          <Card>
            <CardContent>
              <form onSubmit={assessSymbol} className="flex gap-2">
                <div className="relative flex-1">
                  <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-content-faint" aria-hidden />
                  <input
                    value={symbol}
                    onChange={(e) => setSymbol(e.target.value)}
                    placeholder="NSE symbol — runs Phase 6, then the risk assessment"
                    aria-label="Stock symbol"
                    className="h-9 w-full rounded-md border border-line bg-surface pl-8 pr-3 text-xs"
                  />
                </div>
                <Button type="submit" variant="primary" disabled={assessing}>
                  {assessing ? 'Assessing…' : 'Assess'}
                </Button>
              </form>
            </CardContent>
            <CardFooter>
              This fetches the Phase 6 trade plan, then independently sizes and validates it under
              your active risk profile.
            </CardFooter>
          </Card>
          {assessing ? (
            <LoadingState message={`Assessing ${symbol.toUpperCase()}`} />
          ) : assessError ? (
            <ErrorState title="Could not assess this symbol" detail={assessError} />
          ) : assessment ? (
            <AssessmentView assessment={assessment} />
          ) : (
            <EmptyState icon={ShieldCheck} title="Enter a symbol to risk-assess its trade plan" description="The risk engine sizes the position against every constraint, checks portfolio and loss limits, runs stress scenarios, and approves, reduces or rejects it." />
          )}
        </div>
      ) : null}

      {tab === 'Portfolio' ? (
        <div className="space-y-4">
          <div className="flex justify-end">
            <Button type="button" onClick={loadPortfolio} disabled={portfolioLoading}>
              <RefreshCw className={cn('h-3.5 w-3.5', portfolioLoading && 'animate-spin')} aria-hidden />
              Refresh
            </Button>
          </div>
          {portfolioLoading && !portfolio ? (
            <LoadingState message="Loading portfolio risk" />
          ) : portfolio ? (
            <PortfolioOverview portfolio={portfolio} lossLimits={lossLimits} drawdown={drawdown} />
          ) : (
            <EmptyState icon={Wallet} title="No portfolio data" description="Record positions and closed trades to track portfolio risk, exposure, loss limits and drawdown." />
          )}
        </div>
      ) : null}

      {tab === 'Sizing calculator' ? (
        <div className="space-y-4">
          <Card>
            <CardContent>
              <form onSubmit={runCalc} className="grid gap-2 sm:grid-cols-2 lg:grid-cols-6">
                {(
                  [
                    ['symbol', 'Symbol', 'text'],
                    ['entry', 'Entry', 'number'],
                    ['stop', 'Stop', 'number'],
                    ['target1', 'Target 1', 'number'],
                    ['rr', 'Risk/reward', 'number'],
                    ['sector', 'Sector', 'text'],
                  ] as const
                ).map(([key, label, type]) => (
                  <label key={key} className="block">
                    <span className="label-eyebrow">{label}</span>
                    <input
                      type={type}
                      step="any"
                      value={calc[key]}
                      onChange={(e) => setCalc((c) => ({ ...c, [key]: e.target.value }))}
                      className="mt-0.5 h-8 w-full rounded border border-line bg-surface px-2 text-xs"
                    />
                  </label>
                ))}
                <div className="sm:col-span-2 lg:col-span-6">
                  <Button type="submit" variant="primary" disabled={calcLoading}>
                    <Calculator className="h-3.5 w-3.5" aria-hidden />
                    {calcLoading ? 'Calculating…' : 'Calculate size & assess'}
                  </Button>
                </div>
              </form>
            </CardContent>
            <CardFooter>
              Sizing and the full assessment both run against your active profile and recorded
              portfolio. Position size is the lowest quantity every constraint permits.
            </CardFooter>
          </Card>
          {calcError ? <ErrorState title="Could not calculate" detail={calcError} /> : null}
          {sizing ? (
            <Card>
              <CardHeader>
                <CardTitle>Position size</CardTitle>
              </CardHeader>
              <CardContent>
                <SizingResult sizing={sizing} />
              </CardContent>
            </Card>
          ) : null}
          {calcAssessment ? <AssessmentView assessment={calcAssessment} /> : null}
          {!sizing && !calcError && !calcLoading ? (
            <EmptyState icon={Calculator} title="Enter a trade to size it" description="Provide an entry and a stop; the engine computes the risk-based quantity, applies every constraint, and shows the net risk and stress scenarios." />
          ) : null}
        </div>
      ) : null}

      {tab === 'Risk profile' ? (
        <Card>
          <CardHeader>
            <CardTitle>Risk profile</CardTitle>
          </CardHeader>
          <CardContent>
            {profileError ? <ErrorState title="Profile error" detail={profileError} /> : null}
            {profile ? (
              <ProfileSettings profile={profile} onApply={applyProfile} saving={savingProfile} />
            ) : (
              <LoadingState message="Loading risk profile" />
            )}
          </CardContent>
        </Card>
      ) : null}
    </div>
  )
}
