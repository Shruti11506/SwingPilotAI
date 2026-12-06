import { Database, Server } from 'lucide-react'
import { StatusDot, type StatusTone } from '@/components/ui/status-dot'
import { Tooltip } from '@/components/ui/tooltip'
import type { DatabaseStatus, SystemHealth } from '@/types/api'

const DB_TONE: Record<DatabaseStatus, StatusTone> = {
  ok: 'ok',
  not_configured: 'idle',
  unavailable: 'error',
}

const DB_LABEL: Record<DatabaseStatus, string> = {
  ok: 'Connected',
  not_configured: 'Not set up',
  unavailable: 'Not reachable',
}

/** Live backend and database state in the top bar. Never optimistic. */
export function ConnectionIndicator({
  health,
  error,
  loading,
}: {
  health: SystemHealth | null
  error: string | null
  loading: boolean
}) {
  const backendTone: StatusTone = loading && !health ? 'idle' : error ? 'error' : 'ok'
  const backendLabel = loading && !health ? 'Checking' : error ? 'Offline' : 'Running'

  return (
    <div className="flex items-center gap-1.5">
      <Tooltip
        content={
          error
            ? `Backend not answering: ${error}`
            : health
              ? `${health.service.app} v${health.service.version} · ${health.service.environment}`
              : 'Checking the backend…'
        }
      >
        <div className="flex cursor-default items-center gap-1.5 rounded-full border border-line bg-surface px-2.5 py-1">
          <Server className="h-3 w-3 text-content-faint" aria-hidden />
          <StatusDot tone={backendTone} pulse={backendTone === 'ok'} label={`Backend ${backendLabel}`} />
          <span className="hidden text-2xs font-medium text-content-muted sm:inline">
            {backendLabel}
          </span>
        </div>
      </Tooltip>

      <Tooltip content={health ? health.database.detail : 'Database state comes from the backend.'}>
        <div className="flex cursor-default items-center gap-1.5 rounded-full border border-line bg-surface px-2.5 py-1">
          <Database className="h-3 w-3 text-content-faint" aria-hidden />
          <StatusDot
            tone={health ? DB_TONE[health.database.status] : 'idle'}
            pulse={health?.database.status === 'ok'}
            label={`Database ${health ? DB_LABEL[health.database.status] : 'unknown'}`}
          />
          <span className="hidden text-2xs font-medium text-content-muted sm:inline">
            {health ? DB_LABEL[health.database.status] : '—'}
          </span>
        </div>
      </Tooltip>
    </div>
  )
}
