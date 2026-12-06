import type { JournalEntry } from './types'

interface Props {
  entry: JournalEntry
  onClick: () => void
  onDelete: () => void
}

const OUTCOME_STYLE: Record<string, string> = {
  win: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  loss: 'bg-red-50 text-red-700 border-red-200',
  breakeven: 'bg-amber-50 text-amber-700 border-amber-200',
  open: 'bg-sky-50 text-sky-700 border-sky-200',
}

const SEVERITY_STYLE: Record<string, string> = {
  info: 'text-sky-600',
  warning: 'text-amber-600',
  critical: 'text-red-600',
}

export function EntryCard({ entry, onClick, onDelete }: Props) {
  const outcome = entry.outcome ?? 'open'
  const pnlStr = entry.pnl !== null
    ? `${entry.pnl >= 0 ? '+' : ''}$${Number(entry.pnl).toFixed(2)}`
    : '—'
  const rStr = entry.r_multiple !== null
    ? `${Number(entry.r_multiple) >= 0 ? '+' : ''}${Number(entry.r_multiple).toFixed(2)}R`
    : ''

  return (
    <div
      className="bg-white border border-stone-200 rounded-lg p-4 cursor-pointer hover:border-stone-400 transition-colors"
      onClick={onClick}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2 min-w-0">
          <span className="font-semibold text-stone-900 text-sm">{entry.symbol}</span>
          <span className="text-xs text-stone-500 capitalize">{entry.direction}</span>
          {entry.setup_type && (
            <span className="text-xs bg-stone-100 text-stone-600 px-2 py-0.5 rounded">{entry.setup_type}</span>
          )}
        </div>
        <div className="flex items-center gap-2 shrink-0">
          <span className={`text-xs px-2 py-0.5 rounded border capitalize ${OUTCOME_STYLE[outcome] ?? OUTCOME_STYLE.open}`}>
            {outcome}
          </span>
          <button
            onClick={e => { e.stopPropagation(); onDelete() }}
            className="text-stone-400 hover:text-red-500 transition-colors text-xs"
            title="Delete entry"
          >✕</button>
        </div>
      </div>

      <div className="flex items-center gap-4 mt-2 text-xs text-stone-500">
        <span>{entry.entry_date}</span>
        {entry.exit_date && <span>→ {entry.exit_date}</span>}
        <span>×{Number(entry.shares).toLocaleString()} shares</span>
        <span>@ ${Number(entry.entry_price).toFixed(2)}</span>
      </div>

      {(entry.pnl !== null || entry.r_multiple !== null) && (
        <div className="flex items-center gap-3 mt-2">
          <span className={`text-sm font-medium ${entry.pnl !== null && entry.pnl >= 0 ? 'text-emerald-700' : 'text-red-600'}`}>
            {pnlStr}
          </span>
          {rStr && <span className="text-xs text-stone-500">{rStr}</span>}
          {entry.ai_score !== null && (
            <span className="text-xs text-stone-400 ml-auto">Process: {entry.ai_score}/100</span>
          )}
        </div>
      )}

      {entry.ai_summary && (
        <p className="text-xs text-stone-500 mt-2 line-clamp-2">{entry.ai_summary}</p>
      )}

      {entry.insights.length > 0 && (
        <div className="mt-2 flex flex-wrap gap-1">
          {entry.insights.slice(0, 3).map(ins => (
            <span key={ins.id} className={`text-xs ${SEVERITY_STYLE[ins.severity] ?? 'text-stone-500'}`}>
              • {ins.title}
            </span>
          ))}
        </div>
      )}

      {entry.tags.length > 0 && (
        <div className="flex gap-1.5 mt-2">
          {entry.tags.map(tag => (
            <span
              key={tag.id}
              className="text-xs px-2 py-0.5 rounded-full text-white"
              style={{ backgroundColor: tag.colour }}
            >
              {tag.name}
            </span>
          ))}
        </div>
      )}
    </div>
  )
}
