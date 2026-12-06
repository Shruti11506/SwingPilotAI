import { Card, CardContent, CardFooter, CardHeader, CardTitle } from '@/components/ui/card'
import { Metric } from '@/components/ui/metric'
import { Table, TBody, TD, TH, THead, TR } from '@/components/ui/table'
import { ErrorState } from '@/components/states/error-state'
import { LoadingState } from '@/components/states/loading-state'
import { useAppMeta, useSystemHealth } from '@/hooks/useSystemHealth'
import { formatDuration, formatNumber } from '@/lib/utils'

/** Diagnostics page: everything needed to tell a config problem from an outage. */
export default function System() {
  const health = useSystemHealth()
  const meta = useAppMeta()

  return (
    <div className="mx-auto max-w-4xl space-y-3">
      <Card>
        <CardHeader>
          <CardTitle>Backend</CardTitle>
          {health.refreshing ? (
            <span className="text-2xs text-content-faint">refreshing…</span>
          ) : null}
        </CardHeader>
        <CardContent>
          {health.loading && !health.data ? (
            <LoadingState message="Checking backend" />
          ) : health.error ? (
            <ErrorState
              title="Backend unreachable"
              detail={health.error}
              onRetry={health.refetch}
            />
          ) : health.data ? (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <Metric label="Aggregate status" value={health.data.status} />
              <Metric label="Application" value={health.data.service.app} />
              <Metric label="Version" value={health.data.service.version} />
              <Metric label="Uptime" value={formatDuration(health.data.service.uptime_seconds)} />
            </div>
          ) : null}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Database</CardTitle>
        </CardHeader>
        <CardContent>
          {health.data ? (
            <div className="space-y-3">
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                <Metric label="Status" value={health.data.database.status} />
                <Metric
                  label="Latency"
                  value={
                    health.data.database.latency_ms !== null
                      ? `${formatNumber(health.data.database.latency_ms)} ms`
                      : null
                  }
                />
                <Metric label="Server" value={health.data.database.server_version} />
                <Metric label="Migration" value={health.data.database.migrations_applied} />
              </div>
              <div className="rounded border border-line bg-surface-sunken px-2.5 py-2">
                <div className="label-eyebrow">Connection</div>
                <p className="mt-1 break-all font-mono text-2xs text-content-muted">
                  {health.data.database.url ?? 'DATABASE_URL not set'}
                </p>
                <p className="mt-1 font-mono text-2xs leading-relaxed text-content-faint">
                  {health.data.database.detail}
                </p>
              </div>
            </div>
          ) : (
            <LoadingState message="Checking database" />
          )}
        </CardContent>
        <CardFooter>Passwords are masked by the backend before the URL is returned.</CardFooter>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Roadmap</CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          {meta.data ? (
            <Table>
              <THead>
                <TR>
                  <TH className="w-12">#</TH>
                  <TH>Phase</TH>
                  <TH className="w-28">Status</TH>
                </TR>
              </THead>
              <TBody>
                {meta.data.phases.map((p) => (
                  <TR key={p.key}>
                    <TD className="tabular text-content-faint">{p.number}</TD>
                    <TD>{p.title}</TD>
                    <TD className="text-2xs text-content-muted">{p.status}</TD>
                  </TR>
                ))}
              </TBody>
            </Table>
          ) : (
            <LoadingState message="Loading roadmap" />
          )}
        </CardContent>
      </Card>
    </div>
  )
}
