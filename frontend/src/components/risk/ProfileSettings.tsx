import { useState } from 'react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'
import type { Preset, RiskProfile, RiskProfileUpdate } from '@/types/risk'

const FIELDS: { key: keyof RiskProfileUpdate; label: string; suffix: string; step?: number }[] = [
  { key: 'total_capital', label: 'Total capital', suffix: '₹' },
  { key: 'max_risk_per_trade_pct', label: 'Max risk per trade', suffix: '%', step: 0.1 },
  { key: 'min_risk_reward', label: 'Minimum risk/reward', suffix: ':1', step: 0.1 },
  { key: 'max_portfolio_risk_pct', label: 'Max portfolio risk', suffix: '%', step: 0.5 },
  { key: 'max_capital_deployment_pct', label: 'Max capital deployment', suffix: '%' },
  { key: 'max_open_positions', label: 'Max open positions', suffix: '' },
  { key: 'max_positions_per_sector', label: 'Max positions / sector', suffix: '' },
  { key: 'max_stock_exposure_pct', label: 'Max single-stock exposure', suffix: '%' },
  { key: 'max_sector_exposure_pct', label: 'Max sector exposure', suffix: '%' },
  { key: 'max_daily_loss_pct', label: 'Max daily loss', suffix: '%', step: 0.5 },
  { key: 'max_weekly_loss_pct', label: 'Max weekly loss', suffix: '%', step: 0.5 },
  { key: 'max_drawdown_pct', label: 'Max drawdown', suffix: '%' },
  { key: 'slippage_pct', label: 'Slippage assumption', suffix: '% / side', step: 0.01 },
]

/**
 * The editable risk policy.
 *
 * The note that defaults are configurable policies, not universal rules, is
 * always on screen - the brief is emphatic that this engine does not hand the
 * user "correct" numbers, only a starting point they own.
 */
export function ProfileSettings({
  profile,
  onApply,
  saving,
}: {
  profile: RiskProfile
  onApply: (changes: RiskProfileUpdate) => void
  saving: boolean
}) {
  const [draft, setDraft] = useState<Record<string, string>>({})

  const set = (key: string, value: string) => setDraft((d) => ({ ...d, [key]: value }))
  const applyPreset = (preset: Preset) => onApply({ preset } as RiskProfileUpdate)
  const apply = () => {
    const changes: Record<string, number> = {}
    for (const [key, value] of Object.entries(draft)) {
      const n = Number(value)
      if (value !== '' && !Number.isNaN(n)) changes[key] = n
    }
    onApply(changes as RiskProfileUpdate)
    setDraft({})
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <span className="label-eyebrow">Preset</span>
        {(['conservative', 'moderate', 'aggressive'] as const).map((preset) => (
          <button
            key={preset}
            type="button"
            onClick={() => applyPreset(preset)}
            disabled={saving}
            className={cn(
              'tab-pill px-2.5 py-1 text-2xs capitalize',
              profile.preset === preset
                ? 'tab-pill-active'
                : 'border-line bg-surface text-content-muted hover:-translate-y-[1px] hover:border-accent/40 hover:bg-accent-soft hover:text-accent-deep hover:shadow-sm',
            )}
          >
            {preset}
          </button>
        ))}
        {profile.preset === 'custom' ? <Badge variant="neutral">custom</Badge> : null}
        {profile.persisted ? (
          <Badge variant="outline">saved</Badge>
        ) : (
          <Badge variant="caution">not persisted</Badge>
        )}
      </div>

      <p className="rounded-md border border-caution/30 bg-caution/5 px-2.5 py-2 text-2xs leading-relaxed text-content-muted">
        {profile.note}
      </p>

      <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
        {FIELDS.map((field) => (
          <label key={field.key as string} className="rounded-md border border-line bg-surface p-2.5">
            <span className="label-eyebrow block">{field.label}</span>
            <span className="mt-1 flex items-baseline gap-1">
              <input
                type="number"
                step={field.step ?? 1}
                defaultValue={profile[field.key as keyof RiskProfile] as number}
                onChange={(e) => set(field.key as string, e.target.value)}
                className="tabular h-7 w-full rounded border border-line bg-surface-raised px-2 text-xs"
              />
              <span className="text-2xs text-content-faint">{field.suffix}</span>
            </span>
          </label>
        ))}
      </div>

      <div className="grid gap-2 grid-cols-2 lg:grid-cols-4">
        {(
          [
            ['Max risk / trade', profile.max_risk_per_trade_amount],
            ['Max portfolio risk', profile.max_portfolio_risk_amount],
            ['Max deployable', profile.max_deployable_amount],
            ['Available cash', profile.available_cash],
          ] as const
        ).map(([label, value]) => (
          <div key={label} className="rounded-md border border-line bg-surface-raised/40 p-2.5">
            <div className="label-eyebrow">{label}</div>
            <div className="tabular mt-0.5 text-sm font-medium text-content">
              ₹{value.toLocaleString('en-IN', { maximumFractionDigits: 0 })}
            </div>
          </div>
        ))}
      </div>

      <div className="flex items-center gap-2">
        <Button type="button" variant="primary" onClick={apply} disabled={saving || !Object.keys(draft).length}>
          {saving ? 'Saving…' : 'Apply changes'}
        </Button>
        {Object.keys(draft).length ? (
          <span className="text-2xs text-content-faint">{Object.keys(draft).length} field(s) edited</span>
        ) : null}
      </div>
    </div>
  )
}
