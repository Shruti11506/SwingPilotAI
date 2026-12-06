import { useMemo, useState } from 'react'
import { ArrowDown, ArrowUp } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Table, TBody, TD, TH, THead, TR } from '@/components/ui/table'
import { ScoreBadge } from './ScoreBadge'
import { cn } from '@/lib/utils'
import type { CandidateInfo } from '@/types/scanner'

type SortKey = 'rank' | 'score' | 'change' | 'rs' | 'rsi' | 'relvol' | 'atr'

function Cell({ value, suffix = '', digits = 2, signed = false }: {
  value: number | null
  suffix?: string
  digits?: number
  signed?: boolean
}) {
  if (value === null || value === undefined) {
    return <span className="text-content-faint">—</span>
  }
  return (
    <span className={cn('tabular', signed && (value >= 0 ? 'text-bull' : 'text-bear'))}>
      {signed && value >= 0 ? '+' : ''}
      {value.toFixed(digits)}
      {suffix}
    </span>
  )
}

export function CandidateTable({
  candidates,
  onSelect,
  selected,
}: {
  candidates: CandidateInfo[]
  onSelect: (c: CandidateInfo) => void
  selected?: string | null
}) {
  const [sort, setSort] = useState<SortKey>('rank')
  const [desc, setDesc] = useState(false)

  const sorted = useMemo(() => {
    const value = (c: CandidateInfo): number => {
      switch (sort) {
        case 'score': return c.score.total ?? -1
        case 'change': return c.metrics.change_pct ?? -999
        case 'rs': return c.metrics.relative_strength['1m'] ?? -999
        case 'rsi': return c.metrics.rsi14 ?? -1
        case 'relvol': return c.metrics.relative_volume ?? -1
        case 'atr': return c.metrics.atr_pct ?? -1
        default: return c.rank ?? 999
      }
    }
    return [...candidates].sort((a, b) => (desc ? value(b) - value(a) : value(a) - value(b)))
  }, [candidates, sort, desc])

  function header(key: SortKey, label: string, className?: string) {
    const active = sort === key
    return (
      <TH className={className}>
        <button
          type="button"
          onClick={() => {
            if (active) setDesc(!desc)
            else { setSort(key); setDesc(key !== 'rank') }
          }}
          className={cn('inline-flex items-center gap-1 hover:text-content', active && 'text-content')}
        >
          {label}
          {active ? (
            desc ? <ArrowDown className="h-3 w-3" aria-hidden /> : <ArrowUp className="h-3 w-3" aria-hidden />
          ) : null}
        </button>
      </TH>
    )
  }

  return (
    <Table>
      <THead>
        <TR>
          {header('rank', '#', 'w-10')}
          <TH>Symbol</TH>
          <TH className="hidden lg:table-cell">Company</TH>
          <TH className="text-right">Price</TH>
          {header('change', 'Chg %', 'text-right')}
          <TH className="hidden md:table-cell">Trend</TH>
          {header('rs', 'RS 1m', 'text-right hidden md:table-cell')}
          {header('rsi', 'RSI', 'text-right hidden xl:table-cell')}
          {header('relvol', 'Vol x', 'text-right hidden xl:table-cell')}
          {header('atr', 'ATR %', 'text-right hidden xl:table-cell')}
          {header('score', 'Score', 'text-right')}
        </TR>
      </THead>
      <TBody>
        {sorted.map((c) => (
          <TR
            key={c.symbol}
            className={cn(
              'cursor-pointer',
              selected === c.symbol && 'bg-accent-soft/60',
            )}
            onClick={() => onSelect(c)}
          >
            <TD className="tabular text-content-faint">{c.rank}</TD>
            <TD>
              <div className="flex items-center gap-1.5">
                <span className="font-medium text-content">{c.symbol.replace('.NS', '')}</span>
                {c.mark ? <Badge variant="accent">{c.mark}</Badge> : null}
              </div>
            </TD>
            <TD className="hidden max-w-[16rem] truncate text-content-muted lg:table-cell">
              {c.name}
            </TD>
            <TD className="text-right"><Cell value={c.metrics.price} /></TD>
            <TD className="text-right"><Cell value={c.metrics.change_pct} suffix="%" signed /></TD>
            <TD className="hidden md:table-cell">
              <span className="text-2xs text-content-muted">{c.metrics.trend_label ?? '—'}</span>
            </TD>
            <TD className="hidden text-right md:table-cell">
              <Cell value={c.metrics.relative_strength['1m'] ?? null} suffix="%" signed />
            </TD>
            <TD className="hidden text-right xl:table-cell"><Cell value={c.metrics.rsi14} digits={0} /></TD>
            <TD className="hidden text-right xl:table-cell"><Cell value={c.metrics.relative_volume} /></TD>
            <TD className="hidden text-right xl:table-cell"><Cell value={c.metrics.atr_pct} /></TD>
            <TD className="text-right">
              <ScoreBadge score={c.score.total} disclaimer={c.score.disclaimer} size="sm" />
            </TD>
          </TR>
        ))}
      </TBody>
    </Table>
  )
}
