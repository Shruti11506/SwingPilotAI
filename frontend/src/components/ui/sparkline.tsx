import { useState } from 'react'
import { cn } from '@/lib/utils'

export interface SparkPoint {
  value: number
  at: Date
}

/**
 * Response times this browser has actually measured during the session.
 *
 * Single series, so no legend: the title names it. Nothing is drawn until real
 * samples exist - there is no placeholder curve.
 */
export function Sparkline({
  points,
  unit = 'ms',
  className,
}: {
  points: SparkPoint[]
  unit?: string
  className?: string
}) {
  const [hover, setHover] = useState<number | null>(null)

  if (points.length < 2) {
    return (
      <div
        className={cn(
          'flex h-14 items-center justify-center rounded border border-dashed border-line text-2xs text-content-faint',
          className,
        )}
      >
        Collecting samples…
      </div>
    )
  }

  const W = 240
  const H = 56
  const PAD = 4
  const values = points.map((p) => p.value)
  const min = Math.min(...values)
  const max = Math.max(...values)
  const span = max - min || 1

  const x = (i: number) => PAD + (i * (W - PAD * 2)) / (points.length - 1)
  const y = (v: number) => H - PAD - ((v - min) / span) * (H - PAD * 2)

  const line = points.map((p, i) => `${i === 0 ? 'M' : 'L'}${x(i).toFixed(1)},${y(p.value).toFixed(1)}`).join(' ')
  const area = `${line} L${x(points.length - 1).toFixed(1)},${H} L${x(0).toFixed(1)},${H} Z`
  // Clamp: the samples array is trimmed as new ones arrive, so a stale hover
  // index must never read past the end.
  const active = Math.min(hover === null ? points.length - 1 : hover, points.length - 1)

  return (
    <div className={cn('relative', className)}>
      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="h-14 w-full"
        role="img"
        aria-label={`Response time over the last ${points.length} checks, currently ${points[points.length - 1].value} ${unit}`}
        onMouseLeave={() => setHover(null)}
      >
        <path d={area} fill="hsl(var(--accent) / 0.10)" />
        <path
          d={line}
          fill="none"
          stroke="hsl(var(--accent))"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <circle cx={x(active)} cy={y(points[active].value)} r="3.5" fill="hsl(var(--accent))" stroke="hsl(var(--surface))" strokeWidth="2" />
        {/* Invisible wide hit targets: easier to hover than the 2px line. */}
        {points.map((p, i) => (
          <rect
            key={p.at.getTime()}
            x={x(i) - (W / points.length) / 2}
            y={0}
            width={W / points.length}
            height={H}
            fill="transparent"
            onMouseEnter={() => setHover(i)}
          />
        ))}
      </svg>
      <div className="flex items-baseline justify-between text-2xs text-content-faint">
        <span>
          {hover === null ? 'latest' : points[active].at.toLocaleTimeString()}
        </span>
        <span className="tabular text-content-muted">
          {points[active].value} {unit}
          <span className="ml-1.5 text-content-faint">
            (min {min} / max {max})
          </span>
        </span>
      </div>
    </div>
  )
}
