import { AlertTriangle, Clock, Database } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'
import type { SourceInfo } from '@/types/market'

/** Provenance, always visible. Delayed data is never presented as live. */
export function DataSourceBanner({ source }: { source: SourceInfo }) {
  const tone =
    source.state === 'ok'
      ? 'border-line bg-surface-raised/50'
      : source.state === 'stale'
        ? 'border-caution/40 bg-caution/10'
        : 'border-bear/40 bg-bear/10'

  return (
    <div className={cn('flex flex-wrap items-center gap-x-4 gap-y-2 rounded-lg border px-4 py-2.5', tone)}>
      <div className="flex items-center gap-1.5">
        <Database className="h-3.5 w-3.5 text-content-faint" aria-hidden />
        <span className="text-xs font-medium text-content">{source.name}</span>
        {source.delayed ? <Badge variant="caution">Delayed</Badge> : null}
        {source.state === 'stale' ? <Badge variant="caution">Stale</Badge> : null}
        {source.state === 'unavailable' ? <Badge variant="bear">Unavailable</Badge> : null}
      </div>

      <div className="flex items-center gap-1.5 text-2xs text-content-muted">
        <Clock className="h-3 w-3" aria-hidden />
        {source.as_of_note ?? 'No session data.'}
      </div>

      {source.coverage_pct !== null && source.coverage_pct < 100 ? (
        <div className="flex items-center gap-1.5 text-2xs text-content-muted">
          <AlertTriangle className="h-3 w-3 text-caution" aria-hidden />
          {source.coverage_pct}% of symbols returned data
          {source.failed_symbols.length > 0 ? (
            <span className="text-content-faint">
              (missing: {source.failed_symbols.slice(0, 5).join(', ')}
              {source.failed_symbols.length > 5 ? '…' : ''})
            </span>
          ) : null}
        </div>
      ) : null}

      <span className="ml-auto text-2xs text-content-faint">{source.note}</span>
    </div>
  )
}
