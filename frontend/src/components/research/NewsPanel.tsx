import { useState } from 'react'
import { ExternalLink, Newspaper } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'
import type { EventGroup, NewsFeed, Sentiment, Severity } from '@/types/research'

const SENTIMENT_TONE: Record<Sentiment, 'bull' | 'bear' | 'caution' | 'neutral'> = {
  POSITIVE: 'bull',
  NEGATIVE: 'bear',
  MIXED: 'caution',
  NEUTRAL: 'neutral',
}

const IMPACT_TONE: Record<Severity, 'bear' | 'caution' | 'neutral'> = {
  HIGH: 'bear',
  MEDIUM: 'caution',
  LOW: 'neutral',
}

function ageLabel(hours: number | null): string {
  if (hours === null) return 'time not published'
  if (hours < 1) return 'under an hour old'
  if (hours < 24) return `${Math.round(hours)}h old`
  const days = Math.round(hours / 24)
  return `${days}d old`
}

/**
 * The news feed, grouped by event rather than by article.
 *
 * Three things this panel refuses to blur:
 *   - one event covered by five outlets is ONE catalyst, and the duplicate
 *     count says so;
 *   - sentiment is shown beside its reasoning, never on its own;
 *   - the source tier travels with every item, so an unverified report cannot
 *     be mistaken for an exchange filing.
 */
export function NewsPanel({ feed }: { feed: NewsFeed }) {
  if (feed.unavailable_reason) {
    return (
      <div className="rounded-md border border-caution/30 bg-caution/5 p-3">
        <div className="flex items-center gap-1.5">
          <Newspaper className="h-3.5 w-3.5 text-caution" aria-hidden />
          <span className="label-eyebrow text-caution">No news retrieved</span>
        </div>
        <p className="mt-1.5 text-2xs leading-relaxed text-content-muted">{feed.unavailable_reason}</p>
        {Object.keys(feed.providers_failed).length ? (
          <ul className="mt-1.5 space-y-0.5">
            {Object.entries(feed.providers_failed).map(([provider, reason]) => (
              <li key={provider} className="text-2xs leading-relaxed text-content-faint">
                {provider}: {reason}
              </li>
            ))}
          </ul>
        ) : null}
        <p className="mt-1.5 text-2xs leading-relaxed text-content-faint">
          Nothing was fetched, which is not the same as there being no news.
        </p>
      </div>
    )
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-1.5">
        <Badge variant="accent">{feed.unique_events} events</Badge>
        <Badge variant="outline">{feed.article_count} articles</Badge>
        {feed.duplicates_removed > 0 ? (
          <Badge variant="outline">{feed.duplicates_removed} duplicates grouped</Badge>
        ) : null}
        {(['POSITIVE', 'NEGATIVE', 'MIXED', 'NEUTRAL'] as Sentiment[])
          .filter((s) => (feed.sentiment_counts[s] ?? 0) > 0)
          .map((s) => (
            <Badge key={s} variant={SENTIMENT_TONE[s]}>
              {feed.sentiment_counts[s]} {s.toLowerCase()}
            </Badge>
          ))}
      </div>

      <p className="text-2xs leading-relaxed text-content-muted">{feed.narrative}</p>
      <p className="text-2xs leading-relaxed text-content-faint">{feed.dedupe_note}</p>

      {feed.events.length ? (
        <ul className="space-y-2">
          {feed.events.map((group) => (
            <NewsGroupItem key={group.key} group={group} />
          ))}
        </ul>
      ) : (
        <p className="text-2xs leading-relaxed text-content-faint">
          The providers responded but returned no article matching this company.
        </p>
      )}

      {Object.keys(feed.providers_failed).length ? (
        <div className="rounded-md border border-caution/30 bg-caution/5 p-2.5">
          <div className="label-eyebrow text-caution">Providers that failed</div>
          <ul className="mt-1 space-y-0.5">
            {Object.entries(feed.providers_failed).map(([provider, reason]) => (
              <li key={provider} className="text-2xs leading-relaxed text-content-muted">
                {provider} — {reason}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  )
}

function NewsGroupItem({ group }: { group: EventGroup }) {
  const [open, setOpen] = useState(false)
  const analysis = group.representative
  const article = analysis.article

  return (
    <li className="rounded-md border border-line bg-surface p-2.5">
      <div className="flex flex-wrap items-center gap-1.5">
        <Badge variant={SENTIMENT_TONE[analysis.sentiment]}>{analysis.sentiment}</Badge>
        <Badge variant={IMPACT_TONE[analysis.impact]}>{analysis.impact} impact</Badge>
        <Badge variant="outline">{analysis.classification.label}</Badge>
        <Badge variant="outline">{analysis.horizon.toLowerCase()}</Badge>
        {group.corroborated ? (
          <Badge variant="neutral">{group.source_count} sources</Badge>
        ) : (
          <Badge variant="caution">single source</Badge>
        )}
      </div>

      <h4 className="mt-1.5 text-xs font-medium leading-snug text-content">
        {article.url ? (
          <a
            href={article.url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-start gap-1 hover:text-accent-deep hover:underline"
          >
            <span>{article.title}</span>
            <ExternalLink className="mt-0.5 h-3 w-3 shrink-0 text-content-faint" aria-hidden />
          </a>
        ) : (
          article.title
        )}
      </h4>

      <div className="mt-1 flex flex-wrap gap-x-2.5 gap-y-0.5 text-2xs text-content-faint">
        <span>{article.provider_name ?? 'source not named'}</span>
        <span>· {analysis.source_reliability}</span>
        <span>· {ageLabel(article.age_hours)}</span>
        <span>· {analysis.confidence} confidence</span>
      </div>

      <p className="mt-1.5 text-2xs leading-relaxed text-content-muted">
        <span className="text-content">{analysis.catalyst_or_risk}</span> — {analysis.explanation}
      </p>

      {analysis.materiality.band || analysis.materiality.reason ? (
        <p className="mt-1 text-2xs leading-relaxed text-content-faint">
          Size: {analysis.materiality.detail}
        </p>
      ) : null}

      {analysis.market_reaction.measured ? (
        <p className="mt-1 text-2xs leading-relaxed text-content-faint">
          Price since: {analysis.market_reaction.detail}
        </p>
      ) : analysis.market_reaction.reason ? (
        <p className="mt-1 text-2xs leading-relaxed text-content-faint">
          Price reaction not measured — {analysis.market_reaction.reason}
        </p>
      ) : null}

      <button
        type="button"
        onClick={() => setOpen(!open)}
        aria-expanded={open}
        className="mt-1.5 text-2xs font-medium text-accent-deep hover:underline"
      >
        {open ? 'Hide' : 'Show'} grouping and relevance
      </button>

      {open ? (
        <div className={cn('mt-1.5 space-y-1.5 rounded border border-line bg-surface-raised/50 p-2')}>
          <p className="text-2xs leading-relaxed text-content-muted">{group.summary}</p>
          <p className="text-2xs leading-relaxed text-content-muted">
            Relevance: {analysis.company_relevance}
          </p>
          {group.reasons.length ? (
            <ul className="space-y-0.5">
              {group.reasons.map((reason) => (
                <li key={reason} className="text-2xs leading-relaxed text-content-faint">· {reason}</li>
              ))}
            </ul>
          ) : null}
          {group.members.length > 1 ? (
            <div>
              <div className="label-eyebrow">Also reported by</div>
              <ul className="mt-0.5 space-y-0.5">
                {group.members.slice(1).map((member) => (
                  <li key={member.id} className="text-2xs leading-relaxed text-content-faint">
                    {member.provider_name ?? 'unnamed source'} ({member.source_tier})
                    {member.url ? (
                      <>
                        {' '}
                        <a
                          href={member.url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="text-accent-deep hover:underline"
                        >
                          open
                        </a>
                      </>
                    ) : null}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </div>
      ) : null}
    </li>
  )
}
