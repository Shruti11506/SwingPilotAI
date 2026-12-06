import { useMemo, useState } from 'react'
import { cn } from '@/lib/utils'
import type { CandlePoint } from '@/types/market'

interface Props {
  candles: CandlePoint[]
  /** Horizontal reference bands (support/resistance zones). */
  zones?: { lower: number; upper: number; kind: string }[]
  height?: number
  className?: string
}

/**
 * Close-price line with a hover crosshair.
 *
 * Drawn as plain SVG rather than a charting library: no extra dependency, and
 * it inherits the theme's CSS variables directly.
 */
export function PriceChart({ candles, zones = [], height = 200, className }: Props) {
  const [hover, setHover] = useState<number | null>(null)

  const geometry = useMemo(() => {
    if (candles.length < 2) return null
    const W = 760
    const H = height
    const padX = 8
    const padY = 12
    const lows = candles.map((c) => c.l)
    const highs = candles.map((c) => c.h)
    let min = Math.min(...lows, ...zones.map((z) => z.lower))
    let max = Math.max(...highs, ...zones.map((z) => z.upper))
    const span = max - min || 1
    min -= span * 0.04
    max += span * 0.04
    const range = max - min

    const x = (i: number) => padX + (i * (W - padX * 2)) / (candles.length - 1)
    const y = (v: number) => padY + ((max - v) / range) * (H - padY * 2)
    const line = candles
      .map((c, i) => `${i === 0 ? 'M' : 'L'}${x(i).toFixed(1)},${y(c.c).toFixed(1)}`)
      .join(' ')
    const area = `${line} L${x(candles.length - 1).toFixed(1)},${H} L${x(0).toFixed(1)},${H} Z`
    return { W, H, x, y, line, area, min, max }
  }, [candles, zones, height])

  if (!geometry) {
    return (
      <div
        className={cn(
          'flex items-center justify-center rounded-md border border-dashed border-line text-xs text-content-faint',
          className,
        )}
        style={{ height }}
      >
        Not enough price history to draw a chart.
      </div>
    )
  }

  const { W, H, x, y, line, area } = geometry
  const active = hover === null ? candles.length - 1 : Math.min(hover, candles.length - 1)
  const point = candles[active]
  const first = candles[0].c
  const rising = point.c >= first

  return (
    <div className={cn('relative', className)}>
      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="w-full"
        style={{ height }}
        role="img"
        aria-label={`Closing price over the last ${candles.length} sessions`}
        onMouseLeave={() => setHover(null)}
      >
        {zones.map((z, i) => (
          <rect
            key={`${z.kind}-${i}`}
            x={0}
            y={Math.min(y(z.upper), y(z.lower))}
            width={W}
            height={Math.max(2, Math.abs(y(z.lower) - y(z.upper)))}
            fill={z.kind === 'support' ? 'hsl(var(--bull) / 0.10)' : 'hsl(var(--bear) / 0.10)'}
          />
        ))}

        <path d={area} fill={rising ? 'hsl(var(--bull) / 0.08)' : 'hsl(var(--bear) / 0.08)'} />
        <path
          d={line}
          fill="none"
          stroke={rising ? 'hsl(var(--bull))' : 'hsl(var(--bear))'}
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        />

        <line
          x1={x(active)}
          x2={x(active)}
          y1={0}
          y2={H}
          stroke="hsl(var(--line-strong))"
          strokeWidth="1"
          strokeDasharray="3 3"
        />
        <circle
          cx={x(active)}
          cy={y(point.c)}
          r="4"
          fill={rising ? 'hsl(var(--bull))' : 'hsl(var(--bear))'}
          stroke="hsl(var(--surface))"
          strokeWidth="2"
        />

        {candles.map((c, i) => (
          <rect
            key={c.d}
            x={x(i) - W / candles.length / 2}
            y={0}
            width={W / candles.length}
            height={H}
            fill="transparent"
            onMouseEnter={() => setHover(i)}
          />
        ))}
      </svg>

      <div className="flex items-baseline justify-between px-1 text-2xs text-content-faint">
        <span>{candles[0].d}</span>
        <span className="tabular text-content-muted">
          {point.d} · close{' '}
          <span className="font-medium text-content">
            {point.c.toLocaleString('en-IN', { maximumFractionDigits: 2 })}
          </span>
        </span>
        <span>{candles[candles.length - 1].d}</span>
      </div>
    </div>
  )
}
