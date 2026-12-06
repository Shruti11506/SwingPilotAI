import { useEffect, useRef, useState } from 'react'
import { Database, RefreshCw, Server } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from '@/components/ui/card'
import { CopyButton } from '@/components/ui/copy-button'
import { Sparkline, type SparkPoint } from '@/components/ui/sparkline'
import { StatusDot, type StatusTone } from '@/components/ui/status-dot'
import { ErrorState } from '@/components/states/error-state'
import { LoadingState } from '@/components/states/loading-state'
import { formatDuration } from '@/lib/utils'
import type { DatabaseStatus, SystemHealth } from '@/types/api'

const DB_VIEW: Record<DatabaseStatus, { tone: StatusTone; label: string; plain: string }> = {
  ok: {
    tone: 'ok',
    label: 'Connected',
    plain: 'The database is running and answering queries.',
  },
  not_configured: {
    tone: 'idle',
    label: 'Not set up yet',
    plain: 'No database address is configured, so there is nothing to connect to.',
  },
  unavailable: {
    tone: 'error',
    label: 'Not reachable',
    plain: 'A database is configured but did not answer. It may be stopped.',
  },
}

export function ConnectionPanel({
  health,
  error,
  loading,
  refreshing,
  lastUpdated,
  onRefresh,
}: {
  health: SystemHealth | null
  error: string | null
  loading: boolean
  refreshing: boolean
  lastUpdated: Date | null
  onRefresh: () => void
}) {
  const [history, setHistory] = useState<SparkPoint[]>([])
  const lastStamp = useRef<number | null>(null)

  // Record each measured round trip. These are real samples from this session,
  // not a generated curve: before two checks have completed, nothing is drawn.
  useEffect(() => {
    const ms = health?.database.latency_ms
    if (!lastUpdated || ms === null || ms === undefined) return
    if (lastStamp.current === lastUpdated.getTime()) return
    lastStamp.current = lastUpdated.getTime()
    setHistory((h) => [...h, { value: ms, at: lastUpdated }].slice(-30))
  }, [health, lastUpdated])

  const db = health ? DB_VIEW[health.database.status] : null

  return (
    <Card>
      <CardHeader>
        <CardTitle>Is everything running?</CardTitle>
        <Button size="sm" variant="soft" onClick={onRefresh} disabled={refreshing}>
          <RefreshCw className={refreshing ? 'h-3 w-3 animate-spin' : 'h-3 w-3'} aria-hidden />
          {refreshing ? 'Checking' : 'Check now'}
        </Button>
      </CardHeader>

      <CardContent className="space-y-4">
        {loading && !health ? (
          <LoadingState message="Contacting the backend" />
        ) : error ? (
          <ErrorState
            title="The backend is not answering"
            detail={error}
            onRetry={onRefresh}
            hint="Start it by double-clicking RUN-BACKEND.cmd in the project folder."
            command="uvicorn app.main:app --reload"
          />
        ) : health && db ? (
          <>
            <div className="grid gap-3 sm:grid-cols-2">
              {/* Backend */}
              <div className="rounded-md border border-line bg-surface-raised/40 p-3">
                <div className="flex items-center gap-2">
                  <Server className="h-4 w-4 text-accent" aria-hidden />
                  <span className="text-sm font-medium text-content">Backend</span>
                  <StatusDot tone="ok" pulse label="Backend online" className="ml-auto" />
                  <Badge variant="bull">Running</Badge>
                </div>
                <p className="mt-2 text-xs text-content-muted">
                  Answering requests, up for {formatDuration(health.service.uptime_seconds)}.
                </p>
              </div>

              {/* Database */}
              <div className="rounded-md border border-line bg-surface-raised/40 p-3">
                <div className="flex items-center gap-2">
                  <Database className="h-4 w-4 text-accent" aria-hidden />
                  <span className="text-sm font-medium text-content">Database</span>
                  <StatusDot
                    tone={db.tone}
                    pulse={health.database.status === 'ok'}
                    label={`Database ${db.label}`}
                    className="ml-auto"
                  />
                  <Badge variant={health.database.status === 'ok' ? 'bull' : health.database.status === 'unavailable' ? 'bear' : 'neutral'}>
                    {db.label}
                  </Badge>
                </div>
                <p className="mt-2 text-xs text-content-muted">{db.plain}</p>
              </div>
            </div>

            {health.database.status === 'ok' ? (
              <div className="rounded-md border border-line p-3">
                <div className="mb-1 flex items-baseline justify-between">
                  <span className="text-xs font-medium text-content">Database response time</span>
                  <span className="text-2xs text-content-faint">measured this session</span>
                </div>
                <Sparkline points={history} />
                <p className="mt-2 text-2xs text-content-faint">
                  PostgreSQL {health.database.server_version} · migration{' '}
                  {health.database.migrations_applied ?? 'not applied yet'}
                </p>
              </div>
            ) : (
              <div className="rounded-md border border-line bg-surface-raised/40 p-3">
                <p className="text-xs text-content-muted">{health.database.detail}</p>
                <div className="mt-2 flex items-center gap-2">
                  <span className="text-2xs text-content-faint">Start it with:</span>
                  <code className="rounded bg-surface-sunken px-1.5 py-0.5 text-2xs text-content">
                    docker compose up -d db
                  </code>
                  <CopyButton value="docker compose up -d db" />
                </div>
              </div>
            )}
          </>
        ) : null}
      </CardContent>

      <CardFooter>
        {lastUpdated
          ? `Checked at ${lastUpdated.toLocaleTimeString()}. Refreshes automatically.`
          : 'Nothing here is simulated — every value is read live from the backend.'}
      </CardFooter>
    </Card>
  )
}
