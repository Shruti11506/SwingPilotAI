import { useState } from 'react'
import { cn } from '@/lib/utils'
import type { SeriesPoint } from '@/types/research'

/**
 * Grouped bars with an optional line overlay, drawn as plain SVG.
 *
 * Two rules it enforces, both of which matter for financial series:
 *   - A null value leaves a GAP. It is never drawn as a zero-height bar, which
 *     would read as "the company earned nothing that period".
 *   - Negative values get their own band below a visible zero line, because a
 *     loss plotted as a short positive bar is a lie.
 */
export function SeriesChart({
  title,
  bars,
  line,
  unit = '',
  lineUnit = '%',
  height = 150,
  formatter,
}: {
  title: string
  /** One or two bar series, oldest period first. */
  bars: { label: string; points: SeriesPoint[]; tone?: 'accent' | 'bull' | 'bear' }[]
  /** Optional overlay plotted on its own right-hand scale. */
  line?: { label: string; points: SeriesPoint[] }
  unit?: string
  lineUnit?: string
  height?: number
  formatter?: (value: number) => string
}) {
  const [hover, setHover] = useState<number | null>(null)

  const periods = bars[0]?.points.map(([label]) => label) ?? line?.points.map(([l]) => l) ?? []
  const barValues = bars.flatMap((s) => s.points.map(([, v]) => v)).filter((v): v is number => v !== null)
  const lineValues = (line?.points ?? []).map(([, v]) => v).filter((v): v is number => v !== null)

  if (!periods.length || (!barValues.length && !lineValues.length)) {
    return (
      <div className="rounded-md border border-line bg-surface-raised/40 p-4">
        <div className="label-eyebrow">{title}</div>
        <p className="mt-1.5 text-2xs leading-relaxed text-content-faint">
          No periods could be charted — the provider returned no values for this series.
        </p>
      </div>
    )
  }

  const width = 460
  const padding = { top: 14, right: line ? 38 : 12, bottom: 22, left: 46 }
  const plotWidth = width - padding.left - padding.right
  const plotHeight = height - padding.top - padding.bottom

  const barMax = Math.max(0, ...barValues)
  const barMin = Math.min(0, ...barValues)
  const barSpan = barMax - barMin || 1
  const yFor = (value: number) => padding.top + plotHeight - ((value - barMin) / barSpan) * plotHeight
  const zeroY = yFor(0)

  const lineMax = Math.max(...lineValues, 0)
  const lineMin = Math.min(...lineValues, 0)
  const lineSpan = lineMax - lineMin || 1
  const lineY = (value: number) => padding.top + plotHeight - ((value - lineMin) / lineSpan) * plotHeight

  const slot = plotWidth / periods.length
  const groupGap = slot * 0.22
  const barWidth = Math.max(4, (slot - groupGap) / bars.length)

  const fmt = (value: number) =>
    formatter ? formatter(value) : compact(value)

  // Literal class names only: Tailwind cannot see a class built from a template string.
  const fill = { accent: 'fill-accent', bull: 'fill-bull', bear: 'fill-bear' }

  return (
    <div className="rounded-md border border-line bg-surface p-3">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div className="label-eyebrow">{title}</div>
        <div className="flex flex-wrap items-center gap-2.5">
          {bars.map((series) => (
            <span key={series.label} className="flex items-center gap-1 text-2xs text-content-muted">
              <span
                className={cn('h-2 w-2 rounded-sm', {
                  'bg-accent': (series.tone ?? 'accent') === 'accent',
                  'bg-bull': series.tone === 'bull',
                  'bg-bear': series.tone === 'bear',
                })}
                aria-hidden
              />
              {series.label}
            </span>
          ))}
          {line ? (
            <span className="flex items-center gap-1 text-2xs text-content-muted">
              <span className="h-0.5 w-3 rounded bg-caution" aria-hidden />
              {line.label}
            </span>
          ) : null}
        </div>
      </div>

      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="mt-1.5 w-full"
        role="img"
        aria-label={`${title} by reporting period`}
      >
        {[0, 0.5, 1].map((fraction) => {
          const y = padding.top + plotHeight * fraction
          const value = barMin + barSpan * (1 - fraction)
          return (
            <g key={fraction}>
              <line
                x1={padding.left} x2={width - padding.right} y1={y} y2={y}
                className="stroke-line" strokeWidth="1"
              />
              <text x={padding.left - 5} y={y + 3} textAnchor="end" className="fill-content-faint text-[8px]">
                {fmt(value)}
              </text>
            </g>
          )
        })}

        {barMin < 0 ? (
          <line
            x1={padding.left} x2={width - padding.right} y1={zeroY} y2={zeroY}
            className="stroke-line-strong" strokeWidth="1.5"
          />
        ) : null}

        {periods.map((label, index) => {
          const x = padding.left + index * slot
          return (
            <g key={label}>
              <rect
                x={x} y={padding.top} width={slot} height={plotHeight}
                className={cn('fill-transparent', hover === index && 'fill-accent-soft/40')}
                onMouseEnter={() => setHover(index)}
                onMouseLeave={() => setHover(null)}
              />
              {bars.map((series, seriesIndex) => {
                const value = series.points[index]?.[1]
                if (value === null || value === undefined) return null
                const barY = value >= 0 ? yFor(value) : zeroY
                const barH = Math.max(1, Math.abs(yFor(value) - zeroY))
                return (
                  <rect
                    key={series.label}
                    x={x + groupGap / 2 + seriesIndex * barWidth}
                    y={barY}
                    width={barWidth - 1}
                    height={barH}
                    rx="2"
                    className={cn(fill[series.tone ?? 'accent'], 'opacity-90')}
                  />
                )
              })}
              <text
                x={x + slot / 2} y={height - 7} textAnchor="middle"
                className="fill-content-faint text-[8px]"
              >
                {label}
              </text>
            </g>
          )
        })}

        {line
          ? (() => {
              // Each unbroken run of real values is its own path, so a missing
              // period shows as a break rather than a straight line through it.
              const runs: { x: number; y: number }[][] = []
              let current: { x: number; y: number }[] = []
              line.points.forEach(([, value], index) => {
                if (value === null) {
                  if (current.length) runs.push(current)
                  current = []
                  return
                }
                current.push({ x: padding.left + index * slot + slot / 2, y: lineY(value) })
              })
              if (current.length) runs.push(current)
              return (
                <g>
                  {runs.map((run, index) => (
                    <polyline
                      key={index}
                      points={run.map((p) => `${p.x},${p.y}`).join(' ')}
                      className="fill-none stroke-caution"
                      strokeWidth="1.75"
                      strokeLinejoin="round"
                    />
                  ))}
                  {runs.flat().map((p, index) => (
                    <circle key={index} cx={p.x} cy={p.y} r="2.5" className="fill-caution" />
                  ))}
                  {[lineMax, lineMin].map((value, index) => (
                    <text
                      key={index}
                      x={width - padding.right + 4}
                      y={lineY(value) + 3}
                      className="fill-caution text-[8px]"
                    >
                      {value.toFixed(0)}
                      {lineUnit}
                    </text>
                  ))}
                </g>
              )
            })()
          : null}
      </svg>

      {hover !== null ? (
        <div className="mt-1 rounded border border-line bg-surface-raised px-2 py-1.5 text-2xs">
          <span className="font-medium text-content">{periods[hover]}</span>
          {bars.map((series) => {
            const value = series.points[hover]?.[1]
            return (
              <span key={series.label} className="ml-2 text-content-muted">
                {series.label}:{' '}
                <span className="tabular text-content">
                  {value === null || value === undefined ? 'not reported' : `${fmt(value)}${unit}`}
                </span>
              </span>
            )
          })}
          {line ? (
            <span className="ml-2 text-content-muted">
              {line.label}:{' '}
              <span className="tabular text-content">
                {line.points[hover]?.[1] === null || line.points[hover]?.[1] === undefined
                  ? 'not reported'
                  : `${(line.points[hover]![1] as number).toFixed(2)}${lineUnit}`}
              </span>
            </span>
          ) : null}
        </div>
      ) : null}
    </div>
  )
}

/** Indian-market readable magnitudes. Crore and lakh, not millions. */
export function compact(value: number): string {
  const abs = Math.abs(value)
  if (abs >= 1e12) return `${(value / 1e7).toFixed(0)}cr`
  if (abs >= 1e7) return `${(value / 1e7).toFixed(abs >= 1e9 ? 0 : 1)}cr`
  if (abs >= 1e5) return `${(value / 1e5).toFixed(1)}L`
  if (abs >= 1000) return value.toFixed(0)
  return value.toFixed(abs < 10 ? 2 : 1)
}
