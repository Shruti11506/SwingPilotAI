import { useMemo, useState } from 'react'
import { cn } from '@/lib/utils'
import type { Candle } from '@/types/technical'

interface Overlay {
  key: string
  values: (number | null)[]
  color: string
  label: string
}

interface Zone {
  kind: string
  lower: number
  upper: number
  strength: number
}

/**
 * Candlestick chart with EMA overlays, support/resistance bands, a volume strip
 * and a hover crosshair. Plain SVG: no charting dependency, and it inherits the
 * theme's CSS variables directly.
 */
export function CandlestickChart({
  candles,
  overlays = [],
  zones = [],
  height = 320,
  className,
}: {
  candles: Candle[]
  overlays?: Overlay[]
  zones?: Zone[]
  height?: number
  className?: string
}) {
  const [hover, setHover] = useState<number | null>(null)

  const geometry = useMemo(() => {
    if (candles.length < 2) return null
    const W = 900
    const priceH = height * 0.78
    const volH = height - priceH - 8
    const padX = 6

    const lows = candles.map((c) => c.l)
    const highs = candles.map((c) => c.h)
    const overlayValues = overlays.flatMap((o) =>
      o.values.filter((v): v is number => v !== null),
    )
    let min = Math.min(...lows, ...overlayValues, ...zones.map((z) => z.lower))
    let max = Math.max(...highs, ...overlayValues, ...zones.map((z) => z.upper))
    const span = max - min || 1
    min -= span * 0.03
    max += span * 0.03
    const range = max - min

    const step = (W - padX * 2) / candles.length
    const bodyW = Math.max(1.2, step * 0.62)
    const x = (i: number) => padX + i * step + step / 2
    const y = (v: number) => ((max - v) / range) * priceH

    const maxVol = Math.max(...candles.map((c) => c.v ?? 0), 1)
    const vy = (v: number) => priceH + 8 + volH - (v / maxVol) * volH

    return { W, priceH, volH, step, bodyW, x, y, vy, min, max }
  }, [candles, overlays, zones, height])

  if (!geometry) {
    return (
      <div
        className={cn(
          'flex items-center justify-center rounded-md border border-dashed border-line text-xs text-content-faint',
          className,
        )}
        style={{ height }}
      >
        Not enough candles to draw a chart.
      </div>
    )
  }

  const { W, priceH, x, y, vy, step, bodyW } = geometry
  const active = hover === null ? candles.length - 1 : Math.min(hover, candles.length - 1)
  const point = candles[active]

  return (
    <div className={cn('relative', className)}>
      <svg
        viewBox={`0 0 ${W} ${height}`}
        className="w-full"
        style={{ height }}
        role="img"
        aria-label={`Candlestick chart of ${candles.length} sessions`}
        onMouseLeave={() => setHover(null)}
      >
        {zones.map((z, i) => (
          <rect
            key={`${z.kind}-${i}`}
            x={0}
            y={Math.min(y(z.upper), y(z.lower))}
            width={W}
            height={Math.max(1.5, Math.abs(y(z.lower) - y(z.upper)))}
            fill={z.kind === 'support' ? 'hsl(var(--bull) / 0.10)' : 'hsl(var(--bear) / 0.10)'}
          />
        ))}

        {candles.map((c, i) => {
          const up = c.c >= c.o
          const colour = up ? 'hsl(var(--bull))' : 'hsl(var(--bear))'
          return (
            <g key={c.d}>
              <line x1={x(i)} x2={x(i)} y1={y(c.h)} y2={y(c.l)} stroke={colour} strokeWidth="1" />
              <rect
                x={x(i) - bodyW / 2}
                y={Math.min(y(c.o), y(c.c))}
                width={bodyW}
                height={Math.max(1, Math.abs(y(c.o) - y(c.c)))}
                fill={colour}
              />
              <rect
                x={x(i) - step / 2}
                y={priceH + 8 + (geometry.volH - ((c.v ?? 0) / Math.max(...candles.map((k) => k.v ?? 0), 1)) * geometry.volH)}
                width={Math.max(1, step * 0.7)}
                height={Math.max(
                  1,
                  ((c.v ?? 0) / Math.max(...candles.map((k) => k.v ?? 0), 1)) * geometry.volH,
                )}
                fill={colour}
                opacity={0.35}
              />
            </g>
          )
        })}

        {overlays.map((o) => {
          const path = o.values
            .map((v, i) => (v === null ? null : `${x(i).toFixed(1)},${y(v).toFixed(1)}`))
            .filter(Boolean) as string[]
          if (path.length < 2) return null
          return (
            <polyline
              key={o.key}
              points={path.join(' ')}
              fill="none"
              stroke={o.color}
              strokeWidth="1.5"
              strokeLinejoin="round"
            />
          )
        })}

        <line
          x1={x(active)}
          x2={x(active)}
          y1={0}
          y2={height}
          stroke="hsl(var(--line-strong))"
          strokeWidth="1"
          strokeDasharray="3 3"
        />

        {candles.map((c, i) => (
          <rect
            key={`hit-${c.d}`}
            x={x(i) - step / 2}
            y={0}
            width={step}
            height={height}
            fill="transparent"
            onMouseEnter={() => setHover(i)}
          />
        ))}
      </svg>

      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 px-1 text-2xs">
        <span className="tabular text-content-muted">
          {point.d} · O {point.o.toFixed(2)} H {point.h.toFixed(2)} L {point.l.toFixed(2)}{' '}
          <span className="font-medium text-content">C {point.c.toFixed(2)}</span>
          {point.v !== null ? ` · vol ${point.v.toLocaleString('en-IN')}` : ''}
        </span>
        <span className="flex items-center gap-2.5">
          {overlays.map((o) => (
            <span key={o.key} className="flex items-center gap-1 text-content-faint">
              <span className="inline-block h-0.5 w-3" style={{ background: o.color }} />
              {o.label}
            </span>
          ))}
        </span>
      </div>
    </div>
  )
}
