import { useEffect, useMemo, useState } from 'react'
import { Play, RotateCcw, Search, SlidersHorizontal } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from '@/components/ui/card'
import { EmptyState } from '@/components/states/empty-state'
import { ErrorState } from '@/components/states/error-state'
import { LoadingState } from '@/components/states/loading-state'
import { CandidateDetail } from '@/components/scanner/CandidateDetail'
import { CandidateTable } from '@/components/scanner/CandidateTable'
import { api, ApiError } from '@/lib/api'
import { cn } from '@/lib/utils'
import type {
  CandidateInfo,
  MarkValue,
  ProfileInfo,
  ScanResponse,
  UniverseList,
} from '@/types/scanner'

const STATUS_TONE: Record<string, 'bull' | 'caution' | 'bear'> = {
  completed: 'bull',
  partial: 'caution',
  failed: 'bear',
}

export default function Scanner() {
  const [universes, setUniverses] = useState<UniverseList | null>(null)
  const [profiles, setProfiles] = useState<ProfileInfo[]>([])
  const [universe, setUniverse] = useState('nifty100')
  const [profile, setProfile] = useState('momentum_breakout')
  const [limit, setLimit] = useState(25)
  const [minPrice, setMinPrice] = useState('')
  const [maxAtr, setMaxAtr] = useState('')
  const [showFilters, setShowFilters] = useState(false)

  const [scan, setScan] = useState<ScanResponse | null>(null)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [selected, setSelected] = useState<CandidateInfo | null>(null)
  const [showRejections, setShowRejections] = useState(false)
  const [marking, setMarking] = useState(false)
  const [notice, setNotice] = useState<string | null>(null)

  useEffect(() => {
    api.universes().then(setUniverses).catch(() => setUniverses(null))
    api.scanProfiles().then(setProfiles).catch(() => setProfiles([]))
  }, [])

  const activeProfile = useMemo(
    () => profiles.find((p) => p.key === profile) ?? null,
    [profiles, profile],
  )

  async function runScan() {
    setRunning(true)
    setError(null)
    setSelected(null)
    setNotice(null)
    try {
      const eligibility: Record<string, number | boolean | null> = {}
      if (minPrice.trim()) eligibility.min_price = Number(minPrice)
      if (maxAtr.trim()) eligibility.max_atr_pct = Number(maxAtr)

      const result = await api.runScan({
        universe,
        profile,
        limit,
        persist: true,
        eligibility: Object.keys(eligibility).length ? eligibility : undefined,
      })
      setScan(result)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : String(err))
    } finally {
      setRunning(false)
    }
  }

  async function mark(candidate: CandidateInfo, value: MarkValue) {
    setMarking(true)
    setNotice(null)
    try {
      await api.setMark(candidate.symbol.replace('.NS', ''), value)
      setScan((prev) =>
        prev
          ? {
              ...prev,
              candidates: prev.candidates.map((c) =>
                c.symbol === candidate.symbol ? { ...c, mark: value } : c,
              ),
            }
          : prev,
      )
      setSelected((prev) => (prev ? { ...prev, mark: value } : prev))
    } catch (err) {
      setNotice(
        err instanceof ApiError
          ? `Could not save the mark: ${err.message}`
          : 'Could not save the mark.',
      )
    } finally {
      setMarking(false)
    }
  }

  return (
    <div className="mx-auto max-w-7xl space-y-5">
      <header>
        <h1 className="text-xl font-semibold tracking-tight text-content">Stock Scanner</h1>
        <p className="text-xs text-content-muted">
          Deterministic screening across a chosen universe. Every stock that does not make
          the list has a stated reason.
        </p>
      </header>

      {/* configuration */}
      <Card>
        <CardHeader>
          <CardTitle>Scan setup</CardTitle>
          <Button size="sm" variant="ghost" onClick={() => setShowFilters(!showFilters)}>
            <SlidersHorizontal className="h-3 w-3" aria-hidden />
            {showFilters ? 'Hide filters' : 'Filters'}
          </Button>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-3">
            <label className="block">
              <span className="label-eyebrow">Universe</span>
              <select
                value={universe}
                onChange={(e) => setUniverse(e.target.value)}
                className="mt-1 h-9 w-full rounded-md border border-line bg-surface px-2 text-xs text-content"
              >
                {(universes?.available ?? [{ key: 'nifty100', name: 'NIFTY 100' }]).map((u) => (
                  <option key={u.key} value={u.key}>{u.name}</option>
                ))}
              </select>
            </label>

            <label className="block">
              <span className="label-eyebrow">Profile</span>
              <select
                value={profile}
                onChange={(e) => setProfile(e.target.value)}
                className="mt-1 h-9 w-full rounded-md border border-line bg-surface px-2 text-xs text-content"
              >
                {profiles.map((p) => (
                  <option key={p.key} value={p.key}>{p.name}</option>
                ))}
              </select>
            </label>

            <label className="block">
              <span className="label-eyebrow">Max results</span>
              <input
                type="number"
                min={1}
                max={200}
                value={limit}
                onChange={(e) => setLimit(Number(e.target.value))}
                className="mt-1 h-9 w-full rounded-md border border-line bg-surface px-2 text-xs text-content"
              />
            </label>
          </div>

          {activeProfile ? (
            <div className="rounded-md bg-surface-raised/60 px-3 py-2.5">
              <p className="text-xs text-content-muted">{activeProfile.description}</p>
              <p className="mt-1 text-2xs text-content-faint">{activeProfile.caveat}</p>
              <ul className="mt-2 flex flex-wrap gap-1.5">
                {activeProfile.criteria.map((c) => (
                  <li key={c.key}>
                    <Badge variant={c.required ? 'neutral' : 'outline'}>
                      {c.label}{c.required ? '' : ' (optional)'}
                    </Badge>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}

          {showFilters ? (
            <div className="grid gap-3 rounded-md border border-line px-3 py-3 sm:grid-cols-2">
              <label className="block">
                <span className="label-eyebrow">Minimum price (₹)</span>
                <input
                  value={minPrice}
                  onChange={(e) => setMinPrice(e.target.value)}
                  placeholder="default 20"
                  className="mt-1 h-9 w-full rounded-md border border-line bg-surface px-2 text-xs"
                />
              </label>
              <label className="block">
                <span className="label-eyebrow">Maximum ATR (% of price)</span>
                <input
                  value={maxAtr}
                  onChange={(e) => setMaxAtr(e.target.value)}
                  placeholder="default 12"
                  className="mt-1 h-9 w-full rounded-md border border-line bg-surface px-2 text-xs"
                />
              </label>
            </div>
          ) : null}

          <div className="flex items-center gap-2">
            <Button variant="primary" onClick={runScan} disabled={running}>
              <Play className="h-3 w-3" aria-hidden />
              {running ? 'Scanning…' : 'Run scan'}
            </Button>
            {scan ? (
              <Button variant="ghost" size="sm" onClick={runScan} disabled={running}>
                <RotateCcw className="h-3 w-3" aria-hidden /> Re-run
              </Button>
            ) : null}
          </div>
        </CardContent>
      </Card>

      {running ? (
        <Card>
          <CardContent>
            <LoadingState message="Downloading and evaluating the universe — a first run can take a minute or more" />
          </CardContent>
        </Card>
      ) : null}

      {error ? (
        <ErrorState
          title="The scan could not run"
          hint="Nothing is shown rather than partial or estimated results."
          detail={error}
          onRetry={runScan}
        />
      ) : null}

      {scan && !running ? (
        <>
          <Card>
            <CardHeader>
              <CardTitle>
                {scan.passed} candidate{scan.passed === 1 ? '' : 's'} from {scan.universe_name}
              </CardTitle>
              <Badge variant={STATUS_TONE[scan.status]}>{scan.status}</Badge>
            </CardHeader>
            <CardContent className="space-y-3 p-0">
              <div className="grid grid-cols-2 gap-3 px-4 pt-4 sm:grid-cols-5">
                {[
                  { label: 'Evaluated', value: scan.evaluated },
                  { label: 'Passed', value: scan.passed },
                  { label: 'Rejected', value: scan.rejected },
                  { label: 'Duration', value: `${(scan.duration_ms / 1000).toFixed(1)}s` },
                  { label: 'Data session', value: scan.data_as_of ?? '—' },
                ].map((s) => (
                  <div key={s.label}>
                    <div className="label-eyebrow">{s.label}</div>
                    <div className="tabular text-sm text-content">{s.value}</div>
                  </div>
                ))}
              </div>

              {scan.warnings.length || scan.provider_errors.length ? (
                <ul className="mx-4 space-y-1 rounded-md bg-caution/10 px-3 py-2">
                  {[...scan.provider_errors, ...scan.warnings].map((w) => (
                    <li key={w} className="text-2xs text-content-muted">{w}</li>
                  ))}
                </ul>
              ) : null}

              {scan.candidates.length ? (
                <CandidateTable
                  candidates={scan.candidates}
                  onSelect={setSelected}
                  selected={selected?.symbol}
                />
              ) : (
                <EmptyState
                  icon={Search}
                  title="No stock met every requirement"
                  description="That is a real result, not an error. Open the rejection list below to see exactly which rule each stock failed, or relax the filters."
                />
              )}
            </CardContent>
            <CardFooter>
              {scan.source ?? 'Market data'} · {scan.delayed ? 'delayed' : 'real-time'} ·{' '}
              {scan.score_disclaimer}
            </CardFooter>
          </Card>

          {selected ? (
            <Card>
              <CardHeader>
                <CardTitle>Candidate detail</CardTitle>
                <Button size="sm" variant="ghost" onClick={() => setSelected(null)}>Close</Button>
              </CardHeader>
              <CardContent>
                {notice ? (
                  <p className="mb-3 rounded-md bg-caution/10 px-3 py-2 text-2xs text-content-muted">
                    {notice}
                  </p>
                ) : null}
                <CandidateDetail
                  candidate={selected}
                  profileName={scan.profile_name}
                  dataAsOf={scan.data_as_of}
                  busy={marking}
                  onMark={(value) => mark(selected, value)}
                />
              </CardContent>
            </Card>
          ) : null}

          <Card>
            <CardHeader>
              <CardTitle>Rejected ({scan.rejections.length})</CardTitle>
              <Button size="sm" variant="ghost" onClick={() => setShowRejections(!showRejections)}>
                {showRejections ? 'Hide' : 'Show reasons'}
              </Button>
            </CardHeader>
            {showRejections ? (
              <CardContent className="p-0">
                <ul className="divide-y divide-line">
                  {scan.rejections.map((r) => (
                    <li key={r.symbol} className="flex flex-wrap items-baseline gap-x-2 px-4 py-2">
                      <span className="w-24 shrink-0 text-xs font-medium text-content">
                        {r.symbol.replace('.NS', '')}
                      </span>
                      <Badge variant={r.stage === 'eligibility' ? 'outline' : 'neutral'}>
                        {r.code}
                      </Badge>
                      <span className="min-w-0 flex-1 text-2xs text-content-muted">{r.reason}</span>
                    </li>
                  ))}
                </ul>
              </CardContent>
            ) : null}
          </Card>
        </>
      ) : null}

      {!scan && !running && !error ? (
        <Card>
          <CardContent className="p-0">
            <EmptyState
              icon={Play}
              title="No scan has been run yet"
              description="Pick a universe and a profile, then run a scan. Results are computed from live market data each time — nothing is pre-populated."
            />
          </CardContent>
        </Card>
      ) : null}
    </div>
  )
}
