import { cn } from '@/lib/utils'

/** A small line panel for RSI or MACD beneath the price chart. */
export function IndicatorPanel({
  title,
  series,
  bands,
  histogram,
  height = 90,
  valueLabel,
  className,
}: {
  title: string
  series: { key: string; values: (number | null)[]; color: string; label: string }[]
  bands?: { value: number; label: string }[]
  histogram?: (number | null)[]
  height?: number
  valueLabel?: string
  className?: string
}) {
  const all = [
    ...series.flatMap((s) => s.values.filter((v): v is number => v !== null)),
    ...(histogram?.filter((v): v is number => v !== null) ?? []),
    ...(bands?.map((b) => b.value) ?? []),
  ]
  if (all.length < 2) {
    return (
      <div className={cn('rounded-md border border-dashed border-line px-3 py-4', className)}>
        <div className="label-eyebrow">{title}</div>
        <p className="mt-1 text-2xs text-content-faint">
          Not enough history to calculate {title}.
        </p>
      </div>
    )
  }

  const W = 900
  const pad = 6
  let min = Math.min(...all)
  let max = Math.max(...all)
  const span = max - min || 1
  min -= span * 0.1
  max += span * 0.1
  const length = Math.max(series[0]?.values.length ?? 0, histogram?.length ?? 0)
  const x = (i: number) => pad + (i * (W - pad * 2)) / Math.max(1, length - 1)
  const y = (v: number) => ((max - v) / (max - min)) * height
  const zeroY = y(0)

  return (
    <div className={cn('rounded-md border border-line px-3 py-2', className)}>
      <div className="flex items-baseline justify-between">
        <span className="label-eyebrow">{title}</span>
        {valueLabel ? <span className="tabular text-2xs text-content-muted">{valueLabel}</span> : null}
      </div>
      <svg viewBox={`0 0 ${W} ${height}`} className="mt-1 w-full" style={{ height }} aria-hidden>
        {bands?.map((b) => (
          <g key={b.label}>
            <line
              x1={0} x2={W} y1={y(b.value)} y2={y(b.value)}
              stroke="hsl(var(--line-strong))" strokeWidth="1" strokeDasharray="4 4"
            />
            <text x={4} y={y(b.value) - 2} className="fill-content-faint" style={{ fontSize: 9 }}>
              {b.label}
            </text>
          </g>
        ))}

        {histogram
          ? histogram.map((v, i) =>
              v === null ? null : (
                <rect
                  key={i}
                  x={x(i) - 1.5}
                  y={Math.min(zeroY, y(v))}
                  width={3}
                  height={Math.max(1, Math.abs(zeroY - y(v)))}
                  fill={v >= 0 ? 'hsl(var(--bull) / 0.55)' : 'hsl(var(--bear) / 0.55)'}
                />
              ),
            )
          : null}

        {series.map((s) => {
          const points = s.values
            .map((v, i) => (v === null ? null : `${x(i).toFixed(1)},${y(v).toFixed(1)}`))
            .filter(Boolean) as string[]
          if (points.length < 2) return null
          return (
            <polyline key={s.key} points={points.join(' ')} fill="none" stroke={s.color} strokeWidth="1.5" />
          )
        })}
      </svg>
    </div>
  )
}
