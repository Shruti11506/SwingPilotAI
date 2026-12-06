import type { AIContext } from './types'

interface Props {
  ctx: AIContext
}

export function AIContextPanel({ ctx }: Props) {
  return (
    <div className="space-y-4">
      <div className="bg-stone-50 border border-stone-200 rounded-lg p-4">
        <h3 className="text-xs font-semibold text-stone-500 uppercase tracking-wide mb-2">
          Your Trading Profile Summary
        </h3>
        <p className="text-sm text-stone-700 leading-relaxed">{ctx.summary}</p>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
        {[
          { label: 'Win Rate', value: `${(ctx.win_rate * 100).toFixed(1)}%` },
          { label: 'Avg R-Multiple', value: `${ctx.avg_r >= 0 ? '+' : ''}${ctx.avg_r.toFixed(2)}R` },
          { label: 'Plan Adherence', value: `${(ctx.plan_follow_rate * 100).toFixed(0)}%` },
          { label: 'Best Setup', value: ctx.top_setup ?? '—' },
          { label: 'Patterns Found', value: String(ctx.patterns_detected) },
          { label: 'Lessons Logged', value: String(ctx.recent_lessons.length) + ' recent' },
        ].map(item => (
          <div key={item.label} className="bg-white border border-stone-200 rounded-lg p-3">
            <div className="text-xs text-stone-500">{item.label}</div>
            <div className="text-base font-semibold text-stone-900 mt-0.5">{item.value}</div>
          </div>
        ))}
      </div>

      {ctx.recent_lessons.length > 0 && (
        <div className="bg-white border border-stone-200 rounded-lg p-4">
          <h3 className="text-xs font-semibold text-stone-500 uppercase tracking-wide mb-3">
            Recent Lessons for AI Context
          </h3>
          <ul className="space-y-2">
            {ctx.recent_lessons.map((l, i) => (
              <li key={i} className="text-sm text-stone-700 flex gap-2">
                <span className="text-stone-300 shrink-0">•</span>
                <span>{l}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="bg-amber-50 border border-amber-200 rounded-lg p-4 text-sm text-amber-700">
        <strong>How this helps:</strong> This profile is built from your trade journal and feeds
        into the AI Trade Research module's decision engine — giving you personalised context
        rather than generic signals.
      </div>
    </div>
  )
}
