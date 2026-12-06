import type { KnowledgeBase } from './types'

interface Props {
  kb: KnowledgeBase
}

export function KnowledgePanel({ kb }: Props) {
  return (
    <div className="space-y-6">
      {/* Improvement suggestions */}
      <div className="bg-white border border-stone-200 rounded-lg p-4">
        <h3 className="text-xs font-semibold text-stone-500 uppercase tracking-wide mb-3">
          Personalised Improvement Plan
        </h3>
        <ul className="space-y-2">
          {kb.improvement_suggestions.map((s, i) => (
            <li key={i} className="flex gap-2 text-sm text-stone-700">
              <span className="text-stone-400 shrink-0">{i + 1}.</span>
              <span>{s}</span>
            </li>
          ))}
        </ul>
      </div>

      {/* Top setups */}
      {kb.top_setups.length > 0 && (
        <div className="bg-white border border-stone-200 rounded-lg p-4">
          <h3 className="text-xs font-semibold text-stone-500 uppercase tracking-wide mb-3">
            Best Performing Setups
          </h3>
          <div className="space-y-2">
            {kb.top_setups.map((s, i) => (
              <div key={i} className="flex items-center justify-between py-2 border-b border-stone-50 last:border-0">
                <div>
                  <span className="text-sm font-medium text-stone-900">{s.setup_type}</span>
                  <span className="text-xs text-stone-400 ml-2">{s.count} trades</span>
                </div>
                <div className="flex gap-4 text-xs">
                  <span className={s.avg_r >= 0 ? 'text-emerald-700' : 'text-red-600'}>
                    {s.avg_r >= 0 ? '+' : ''}{s.avg_r.toFixed(2)}R avg
                  </span>
                  <span className="text-stone-500">{(s.win_rate * 100).toFixed(0)}% WR</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Lessons learned */}
      {kb.top_lessons.length > 0 && (
        <div className="bg-white border border-stone-200 rounded-lg p-4">
          <h3 className="text-xs font-semibold text-stone-500 uppercase tracking-wide mb-3">
            Key Lessons
          </h3>
          <ul className="space-y-3">
            {kb.top_lessons.slice(0, 10).map((l, i) => (
              <li key={i} className="flex gap-2 text-sm">
                <span className="text-stone-400 shrink-0 text-xs mt-0.5">{l.frequency}×</span>
                <span className="text-stone-700 leading-relaxed">{l.lesson}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}
