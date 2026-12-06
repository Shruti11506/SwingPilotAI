import { useState } from 'react'
import type { MistakePattern } from './types'
import { refreshPatterns } from './api'

interface Props {
  patterns: MistakePattern[]
  onRefresh: (p: MistakePattern[]) => void
}

const CAT_COLOUR: Record<string, string> = {
  discipline: 'bg-purple-50 text-purple-700 border-purple-200',
  psychology: 'bg-amber-50 text-amber-700 border-amber-200',
  risk: 'bg-red-50 text-red-700 border-red-200',
}

export function PatternsPanel({ patterns, onRefresh }: Props) {
  const [loading, setLoading] = useState(false)

  const handleRefresh = async () => {
    setLoading(true)
    try {
      const updated = await refreshPatterns()
      onRefresh(updated)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <p className="text-sm text-stone-500">
          Recurring mistakes detected across your trade history.
        </p>
        <button
          onClick={handleRefresh}
          disabled={loading}
          className="px-3 py-1.5 text-xs border border-stone-200 rounded hover:bg-stone-50 disabled:opacity-50 transition-colors"
        >
          {loading ? 'Scanning…' : 'Re-scan'}
        </button>
      </div>

      {patterns.length === 0 ? (
        <div className="bg-emerald-50 border border-emerald-200 rounded-lg p-6 text-center">
          <p className="text-emerald-700 font-medium">No recurring patterns detected</p>
          <p className="text-emerald-600 text-sm mt-1">Keep logging trades to enable pattern analysis.</p>
        </div>
      ) : (
        <div className="space-y-3">
          {patterns.map(p => (
            <div key={p.id} className="bg-white border border-stone-200 rounded-lg p-4">
              <div className="flex items-start gap-3">
                <span className={`text-xs px-2 py-0.5 rounded border capitalize shrink-0 ${CAT_COLOUR[p.category] ?? 'bg-stone-50 text-stone-600 border-stone-200'}`}>
                  {p.category}
                </span>
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="font-medium text-sm text-stone-900">{p.name}</span>
                    <span className="text-xs text-stone-400">{p.occurrences}×</span>
                  </div>
                  <p className="text-xs text-stone-500 mt-1">{p.description}</p>
                  {p.total_pnl_impact !== 0 && (
                    <p className="text-xs text-red-600 mt-1">
                      Total P&L impact: ${Number(p.total_pnl_impact).toFixed(2)}
                    </p>
                  )}
                </div>
              </div>
              {p.suggestion && (
                <div className="mt-3 bg-stone-50 rounded px-3 py-2 text-xs text-stone-600 border-l-2 border-stone-300">
                  💡 {p.suggestion}
                </div>
              )}
              {p.last_seen && (
                <p className="text-xs text-stone-400 mt-2">Last seen: {p.last_seen}</p>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
