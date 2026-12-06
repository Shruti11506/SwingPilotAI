/**
 * Profile / account icon in the topbar.
 * Compact account snapshot dropdown + Manage Funds modal.
 */
import { useState, useRef, useEffect, useCallback } from 'react'
import { useNavigate } from 'react-router-dom'
import { User, ChevronDown, Wallet, TrendingUp, BarChart2, Settings } from 'lucide-react'
import { cn } from '@/lib/utils'
import { pnlTone, rupees, signedRupees } from '@/lib/money'
import { api } from '@/lib/api'
import type { CapitalSummary } from '@/types/portfolio'
import { ManageFundsModal } from './ManageFundsModal'

export function AccountMenu() {
  const [open, setOpen] = useState(false)
  const [capital, setCapital] = useState<CapitalSummary | null>(null)
  const [fundsOpen, setFundsOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)
  const navigate = useNavigate()

  const load = useCallback(async () => {
    try { setCapital(await api.portfolioCapital()) } catch { /* silent */ }
  }, [])

  useEffect(() => { if (open) void load() }, [open, load])

  useEffect(() => {
    function onDown(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', onDown)
    return () => document.removeEventListener('mousedown', onDown)
  }, [])

  return (
    <>
      <div ref={ref} className="relative">
        <button
          onClick={() => setOpen(v => !v)}
          className="flex h-7 items-center gap-1 rounded-full border border-line bg-surface px-2 text-xs font-medium text-content-muted transition hover:border-accent/60 hover:text-content"
          aria-label="Account menu"
        >
          <User className="h-3.5 w-3.5" />
          <span className="hidden sm:block">My Account</span>
          <ChevronDown className={cn('h-3 w-3 transition-transform', open && 'rotate-180')} />
        </button>

        {open && (
          <div className="absolute right-0 top-9 z-50 w-64 rounded-lg border border-line bg-surface shadow-xl">
            <div className="border-b border-line px-4 py-3">
              <p className="label-eyebrow mb-2">MY ACCOUNT</p>
              {capital ? (
                <div className="space-y-1.5">
                  <MenuRow label="Account value" value={rupees(capital.total_equity ?? capital.available_cash + capital.invested_capital)} />
                  <MenuRow label="Available funds" value={rupees(capital.available_cash)} />
                  <MenuRow label="Invested" value={rupees(capital.invested_capital)} />
                  <MenuRow label="Unrealized P&L" value={signedRupees(capital.unrealized_pnl)} cls={pnlTone(capital.unrealized_pnl)} />
                  <MenuRow label="Realized P&L" value={signedRupees(capital.realized_pnl)} cls={pnlTone(capital.realized_pnl)} />
                </div>
              ) : (
                <p className="text-xs text-content-faint">Loading…</p>
              )}
            </div>
            <div className="p-1.5">
              <MenuBtn icon={<Wallet className="h-3.5 w-3.5" />} label="Manage Funds" onClick={() => { setOpen(false); setFundsOpen(true) }} />
              <MenuBtn icon={<TrendingUp className="h-3.5 w-3.5" />} label="Manage Holdings" onClick={() => { setOpen(false); navigate('/') }} />
              <MenuBtn icon={<BarChart2 className="h-3.5 w-3.5" />} label="Portfolio" onClick={() => { setOpen(false); navigate('/portfolio') }} />
              <MenuBtn icon={<Settings className="h-3.5 w-3.5" />} label="Account Settings" onClick={() => { setOpen(false); navigate('/portfolio') }} />
            </div>
          </div>
        )}
      </div>
      <ManageFundsModal open={fundsOpen} onClose={() => setFundsOpen(false)} onDone={() => void load()} />
    </>
  )
}

function MenuRow({ label, value, cls }: { label: string; value: string; cls?: string }) {
  return (
    <div className="flex items-center justify-between">
      <span className="text-2xs text-content-muted">{label}</span>
      <span className={cn('text-xs font-medium tabular-nums text-content', cls)}>{value}</span>
    </div>
  )
}

function MenuBtn({ icon, label, onClick }: { icon: React.ReactNode; label: string; onClick: () => void }) {
  return (
    <button onClick={onClick} className="flex w-full items-center gap-2 rounded-md px-3 py-1.5 text-xs text-content-muted transition hover:bg-surface-raised hover:text-content">
      {icon}{label}
    </button>
  )
}
