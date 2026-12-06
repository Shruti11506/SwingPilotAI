import { useEffect, useState, type FormEvent } from 'react'
import { Plus, Search, Trash2 } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from '@/components/ui/card'
import { Table, TBody, TD, TH, THead, TR } from '@/components/ui/table'
import { EmptyState } from '@/components/states/empty-state'
import { ErrorState } from '@/components/states/error-state'
import { LoadingState } from '@/components/states/loading-state'
import { api, ApiError } from '@/lib/api'
import type { StockInfo, UniverseDetail, UniverseList, WatchlistInfo } from '@/types/scanner'

export default function Universe() {
  const [list, setList] = useState<UniverseList | null>(null)
  const [selectedKey, setSelectedKey] = useState('nifty100')
  const [detail, setDetail] = useState<UniverseDetail | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [query, setQuery] = useState('')
  const [results, setResults] = useState<StockInfo[] | null>(null)

  const [watchlists, setWatchlists] = useState<WatchlistInfo[] | null>(null)
  const [watchlistError, setWatchlistError] = useState<string | null>(null)
  const [newName, setNewName] = useState('')

  useEffect(() => {
    api.universes().then(setList).catch(() => setList(null))
    loadWatchlists()
  }, [])

  useEffect(() => {
    setLoading(true)
    setError(null)
    api
      .universe(selectedKey)
      .then(setDetail)
      .catch((err) => setError(err instanceof ApiError ? err.message : String(err)))
      .finally(() => setLoading(false))
  }, [selectedKey])

  function loadWatchlists() {
    api
      .watchlists()
      .then((w) => { setWatchlists(w); setWatchlistError(null) })
      .catch((err) => {
        setWatchlists(null)
        setWatchlistError(err instanceof ApiError ? err.message : String(err))
      })
  }

  async function search(event: FormEvent) {
    event.preventDefault()
    if (!query.trim()) { setResults(null); return }
    try {
      setResults(await api.searchStocks(query))
    } catch {
      setResults([])
    }
  }

  async function createWatchlist(event: FormEvent) {
    event.preventDefault()
    if (!newName.trim()) return
    try {
      await api.createWatchlist(newName.trim())
      setNewName('')
      loadWatchlists()
    } catch (err) {
      setWatchlistError(err instanceof ApiError ? err.message : String(err))
    }
  }

  const rows = results ?? detail?.constituents ?? []

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <header>
        <h1 className="text-xl font-semibold tracking-tight text-content">Stock Universe</h1>
        <p className="text-xs text-content-muted">
          The lists the scanner can draw from, and your own watchlists.
        </p>
      </header>

      <div className="grid gap-5 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>{detail?.name ?? 'Universe'}</CardTitle>
            <select
              value={selectedKey}
              onChange={(e) => { setSelectedKey(e.target.value); setResults(null) }}
              className="h-8 rounded-md border border-line bg-surface px-2 text-xs text-content"
            >
              {(list?.available ?? []).filter((u) => u.refreshable).map((u) => (
                <option key={u.key} value={u.key}>{u.name}</option>
              ))}
            </select>
          </CardHeader>

          <CardContent className="space-y-3 p-0">
            <form onSubmit={search} className="flex gap-2 px-4 pt-4">
              <div className="relative flex-1">
                <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-content-faint" aria-hidden />
                <input
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Search by symbol or company name…"
                  aria-label="Search stocks"
                  className="h-9 w-full rounded-md border border-line bg-surface pl-8 pr-3 text-xs"
                />
              </div>
              <Button type="submit" size="md">Search</Button>
              {results ? (
                <Button type="button" variant="ghost" size="md" onClick={() => { setResults(null); setQuery('') }}>
                  Clear
                </Button>
              ) : null}
            </form>

            {loading ? (
              <LoadingState message="Loading constituents" />
            ) : error ? (
              <div className="px-4 pb-4">
                <ErrorState
                  title="Could not load this universe"
                  hint="Constituents come from NSE's public index files via the backend."
                  detail={error}
                />
              </div>
            ) : rows.length === 0 ? (
              <EmptyState icon={Search} title="Nothing matched" description="Try a different symbol or company name." />
            ) : (
              <Table>
                <THead>
                  <TR>
                    <TH>Symbol</TH>
                    <TH>Company</TH>
                    <TH className="hidden sm:table-cell">Industry</TH>
                    <TH className="w-16">Exchange</TH>
                  </TR>
                </THead>
                <TBody>
                  {rows.slice(0, 200).map((s) => (
                    <TR key={s.symbol}>
                      <TD className="font-medium text-content">{s.symbol}</TD>
                      <TD className="text-content-muted">{s.name ?? '—'}</TD>
                      <TD className="hidden text-2xs text-content-faint sm:table-cell">
                        {s.industry ?? '—'}
                      </TD>
                      <TD className="text-2xs text-content-faint">{s.exchange ?? 'NSE'}</TD>
                    </TR>
                  ))}
                </TBody>
              </Table>
            )}
          </CardContent>

          <CardFooter>
            {detail ? (
              <>
                {detail.size} constituents · source {detail.source}
                {detail.as_of ? ` · as of ${detail.as_of}` : ''}
                {detail.is_fallback ? ' · using a checked-in snapshot, may be out of date' : ''}
              </>
            ) : 'Constituents come from NSE public index files.'}
          </CardFooter>
        </Card>

        <div className="space-y-5">
          <Card>
            <CardHeader>
              <CardTitle>Watchlists</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {watchlistError ? (
                <p className="rounded-md bg-surface-raised/60 px-3 py-2 text-2xs leading-relaxed text-content-muted">
                  {watchlistError}
                </p>
              ) : null}

              <form onSubmit={createWatchlist} className="flex gap-2">
                <input
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  placeholder="New watchlist name"
                  aria-label="New watchlist name"
                  className="h-8 flex-1 rounded-md border border-line bg-surface px-2 text-xs"
                />
                <Button type="submit" size="sm" variant="soft">
                  <Plus className="h-3 w-3" aria-hidden /> Add
                </Button>
              </form>

              {watchlists && watchlists.length ? (
                <ul className="space-y-1.5">
                  {watchlists.map((w) => (
                    <li key={w.id} className="flex items-center gap-2 rounded-md border border-line px-2.5 py-2">
                      <div className="min-w-0 flex-1">
                        <div className="truncate text-xs font-medium text-content">{w.name}</div>
                        <div className="text-2xs text-content-faint">
                          {w.symbols.length} symbol{w.symbols.length === 1 ? '' : 's'}
                        </div>
                      </div>
                      <Button
                        size="icon"
                        variant="ghost"
                        aria-label={`Delete ${w.name}`}
                        onClick={async () => { await api.deleteWatchlist(w.id); loadWatchlists() }}
                      >
                        <Trash2 className="h-3.5 w-3.5" aria-hidden />
                      </Button>
                    </li>
                  ))}
                </ul>
              ) : !watchlistError ? (
                <p className="text-2xs text-content-faint">No watchlists yet.</p>
              ) : null}
            </CardContent>
          </Card>

          {list?.unsupported.length ? (
            <Card>
              <CardHeader>
                <CardTitle>Not available</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2.5">
                {list.unsupported.map((u) => (
                  <div key={u.key}>
                    <div className="flex items-center gap-1.5">
                      <span className="text-xs font-medium text-content">{u.name}</span>
                      <Badge variant="outline">unsupported</Badge>
                    </div>
                    <p className="mt-0.5 text-2xs leading-relaxed text-content-muted">{u.reason}</p>
                  </div>
                ))}
              </CardContent>
            </Card>
          ) : null}
        </div>
      </div>
    </div>
  )
}
