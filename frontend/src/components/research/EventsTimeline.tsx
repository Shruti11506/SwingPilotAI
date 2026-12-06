import { CalendarClock } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'
import type { AssessedEvent, EventsFeed, Severity } from '@/types/research'

const TONE: Record<Severity, 'bear' | 'caution' | 'neutral'> = {
  HIGH: 'bear',
  MEDIUM: 'caution',
  LOW: 'neutral',
}

/**
 * Corporate events on a timeline.
 *
 * An event with no date is shown as undated rather than placed at today, and
 * the event types this project cannot retrieve are listed explicitly — an
 * empty calendar must not read as "nothing is scheduled".
 */
export function EventsTimeline({ events }: { events: EventsFeed }) {
  const hasAny = events.upcoming.length > 0 || events.past.length > 0

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-1.5">
        <Badge variant="accent">{events.upcoming.length} upcoming</Badge>
        <Badge variant="outline">{events.past.length} recent</Badge>
        {events.event_risk_within_days !== null ? (
          <Badge variant="caution">event risk in {events.event_risk_within_days}d</Badge>
        ) : null}
        {events.source ? <Badge variant="outline">{events.source}</Badge> : null}
      </div>

      <p className="text-2xs leading-relaxed text-content-muted">{events.summary}</p>

      {events.unavailable_reason ? (
        <div className="rounded-md border border-caution/30 bg-caution/5 p-2.5">
          <p className="text-2xs leading-relaxed text-content-muted">{events.unavailable_reason}</p>
        </div>
      ) : null}

      {hasAny ? (
        <ol className="space-y-0">
          {events.upcoming.map((item, index) => (
            <EventRow key={`u-${index}`} item={item} future />
          ))}
          {events.past.map((item, index) => (
            <EventRow key={`p-${index}`} item={item} future={false} />
          ))}
        </ol>
      ) : (
        <p className="text-2xs leading-relaxed text-content-faint">
          No dated event was retrieved. Read the unsupported list below before concluding
          the calendar is clear.
        </p>
      )}

      {events.news_derived.length ? (
        <div className="rounded-md border border-line bg-surface-raised/40 p-2.5">
          <div className="label-eyebrow">Mentioned in news, not confirmed by a filing</div>
          <ul className="mt-1 space-y-0.5">
            {events.news_derived.map((item, index) => (
              <li key={index} className="text-2xs leading-relaxed text-content-muted">
                {Object.entries(item)
                  .map(([key, value]) => `${key}: ${value}`)
                  .join(' · ')}
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {Object.keys(events.unsupported).length ? (
        <div>
          <div className="label-eyebrow">Event types this build cannot retrieve</div>
          <ul className="mt-1 space-y-0.5">
            {Object.entries(events.unsupported).map(([kind, reason]) => (
              <li key={kind} className="text-2xs leading-relaxed text-content-faint">
                <span className="text-content-muted">{kind}</span> — {reason}
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {Object.keys(events.errors).length ? (
        <div>
          <div className="label-eyebrow text-caution">Retrieval errors</div>
          <ul className="mt-1 space-y-0.5">
            {Object.entries(events.errors).map(([key, reason]) => (
              <li key={key} className="text-2xs leading-relaxed text-content-faint">
                {key} — {reason}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  )
}

function EventRow({ item, future }: { item: AssessedEvent; future: boolean }) {
  return (
    <li className="flex gap-2.5 border-b border-line py-2 last:border-0">
      <div className="flex w-20 shrink-0 flex-col items-start pt-0.5">
        <span className="tabular text-2xs font-medium text-content">
          {item.event.event_date ?? 'undated'}
        </span>
        <span className="text-2xs text-content-faint">
          {item.days_away === null
            ? item.timing
            : future
              ? `in ${item.days_away}d`
              : `${Math.abs(item.days_away)}d ago`}
        </span>
      </div>

      <div
        className={cn(
          'mt-1.5 h-2 w-2 shrink-0 rounded-full',
          item.importance === 'HIGH' ? 'bg-bear' : item.importance === 'MEDIUM' ? 'bg-caution' : 'bg-content-faint',
        )}
        aria-hidden
      />

      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-xs font-medium text-content">{item.event.title}</span>
          <Badge variant={TONE[item.importance]}>{item.importance}</Badge>
          <Badge variant="outline">{item.event.kind}</Badge>
          <Badge variant="outline">{item.event.status}</Badge>
        </div>
        {item.event.detail ? (
          <p className="mt-0.5 text-2xs leading-relaxed text-content-muted">{item.event.detail}</p>
        ) : null}
        {item.potential_catalyst ? (
          <p className="mt-0.5 text-2xs leading-relaxed text-bull">Catalyst: {item.potential_catalyst}</p>
        ) : null}
        {item.potential_risk ? (
          <p className="mt-0.5 text-2xs leading-relaxed text-bear">Risk: {item.potential_risk}</p>
        ) : null}
        <p className="mt-0.5 text-2xs leading-relaxed text-content-faint">
          <CalendarClock className="mr-1 inline h-3 w-3 align-[-2px]" aria-hidden />
          {item.note} · {item.event.source}
        </p>
      </div>
    </li>
  )
}
