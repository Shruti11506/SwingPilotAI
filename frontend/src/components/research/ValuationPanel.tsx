import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'
import type { Valuation } from '@/types/research'
import { compact } from './SeriesChart'

/**
 * Valuation multiples with the reason a multiple is absent or meaningless.
 *
 * A negative-earnings P/E is reported as meaningless rather than as a large
 * number, and a peer comparison states how many peers it actually used — a
 * median of two is not a sector.
 */
export function ValuationPanel({ valuation }: { valuation: Valuation }) {
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-1.5">
        {valuation.market_cap !== null ? (
          <Badge variant="accent">₹{compact(valuation.market_cap)} market cap</Badge>
        ) : (
          <Badge variant="outline">market cap not available</Badge>
        )}
        {valuation.market_cap_band ? <Badge variant="outline">{valuation.market_cap_band}</Badge> : null}
        {valuation.source ? <Badge variant="outline">{valuation.source}</Badge> : null}
      </div>

      <p className="text-2xs leading-relaxed text-content-muted">{valuation.summary}</p>

      <div className="grid gap-2 grid-cols-2 lg:grid-cols-4">
        {valuation.multiples.map((multiple) => (
          <div key={multiple.key} className="rounded-md border border-line bg-surface p-2.5">
            <div className="label-eyebrow truncate">{multiple.label}</div>
            <div className="tabular mt-0.5 text-sm font-medium text-content">
              {multiple.value === null ? '—' : multiple.value.toFixed(2)}
            </div>
            {multiple.value === null ? (
              <p className="mt-1 text-2xs leading-relaxed text-content-faint">
                {multiple.reason ?? 'not computable from the retrieved data'}
              </p>
            ) : (
              <div className="mt-1 flex flex-wrap gap-1">
                {multiple.band ? <Badge variant="outline">{multiple.band}</Badge> : null}
                {multiple.basis ? (
                  <span className="text-2xs text-content-faint">{multiple.basis}</span>
                ) : null}
              </div>
            )}
          </div>
        ))}
      </div>

      {valuation.peers.length ? (
        <div>
          <div className="label-eyebrow">Against peers</div>
          <ul className="mt-1 space-y-1">
            {valuation.peers.map((peer) => (
              <li key={peer.key} className="rounded-md border border-line bg-surface px-2.5 py-2">
                <div className="flex flex-wrap items-baseline justify-between gap-2">
                  <span className="text-xs text-content">{peer.label}</span>
                  <span className="tabular text-2xs text-content-muted">
                    {peer.subject === null ? '—' : peer.subject.toFixed(2)}
                    <span className="text-content-faint">
                      {' '}
                      vs median {peer.peer_median === null ? '—' : peer.peer_median.toFixed(2)}
                    </span>
                  </span>
                </div>
                <div className="mt-0.5 flex flex-wrap items-center gap-1.5">
                  {peer.position ? (
                    <Badge
                      variant={
                        peer.position.includes('below')
                          ? 'bull'
                          : peer.position.includes('above')
                            ? 'caution'
                            : 'neutral'
                      }
                    >
                      {peer.position}
                    </Badge>
                  ) : null}
                  <span className="text-2xs text-content-faint">
                    {peer.peer_count} peer{peer.peer_count === 1 ? '' : 's'}
                    {peer.peers_used.length ? `: ${peer.peers_used.join(', ')}` : ''}
                  </span>
                </div>
                {peer.reason ? (
                  <p className="mt-0.5 text-2xs leading-relaxed text-content-faint">{peer.reason}</p>
                ) : null}
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {valuation.historical.length ? (
        <div>
          <div className="label-eyebrow">Against its own history</div>
          <ul className="mt-1 space-y-1">
            {valuation.historical.map((item) => (
              <li key={item.key} className="rounded-md border border-line bg-surface px-2.5 py-2">
                <div className="flex flex-wrap items-baseline justify-between gap-2">
                  <span className="text-xs text-content">{item.label}</span>
                  <span className="tabular text-2xs text-content-muted">
                    now {item.current === null ? '—' : item.current.toFixed(2)}
                    <span className="text-content-faint">
                      {' '}
                      · median {item.sample_median === null ? '—' : item.sample_median.toFixed(2)}
                    </span>
                  </span>
                </div>
                <div className="mt-0.5 flex flex-wrap items-center gap-1.5">
                  {item.position ? <Badge variant="outline">{item.position}</Badge> : null}
                  <span className="text-2xs text-content-faint">{item.samples.length} samples</span>
                </div>
                {item.limitation ? (
                  <p className="mt-0.5 text-2xs leading-relaxed text-content-faint">{item.limitation}</p>
                ) : null}
                {item.reason ? (
                  <p className="mt-0.5 text-2xs leading-relaxed text-content-faint">{item.reason}</p>
                ) : null}
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {([
        ['Observations', valuation.observations, 'text-content-muted'],
        ['Valuation risks', valuation.risks, 'text-bear'],
        ['Limitations', valuation.limitations, 'text-content-faint'],
      ] as const).map(([title, items, tone]) =>
        items.length ? (
          <div key={title}>
            <div className={cn('label-eyebrow', title === 'Valuation risks' && 'text-bear')}>{title}</div>
            <ul className="mt-1 space-y-0.5">
              {items.map((item) => (
                <li key={item} className={cn('text-2xs leading-relaxed', tone)}>· {item}</li>
              ))}
            </ul>
          </div>
        ) : null,
      )}
    </div>
  )
}
