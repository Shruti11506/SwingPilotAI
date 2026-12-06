/** Rupee + P&L formatting shared across the portfolio UI. A null value is an
 *  explicit em-dash — an unknown figure is never shown as ₹0. */
export function rupees(value: number | null | undefined, fractionDigits = 0): string {
  if (value === null || value === undefined) return '—'
  return `₹${value.toLocaleString('en-IN', { maximumFractionDigits: fractionDigits, minimumFractionDigits: 0 })}`
}

export function signedRupees(value: number | null | undefined): string {
  if (value === null || value === undefined) return '—'
  const sign = value > 0 ? '+' : ''
  return `${sign}${rupees(value, 0)}`
}

export function pct(value: number | null | undefined, digits = 2): string {
  if (value === null || value === undefined) return '—'
  const sign = value > 0 ? '+' : ''
  return `${sign}${value.toFixed(digits)}%`
}

/** Tailwind text tone for a P&L value: green up, red down, muted flat/unknown. */
export function pnlTone(value: number | null | undefined): string {
  if (value === null || value === undefined || value === 0) return 'text-content-muted'
  return value > 0 ? 'text-bull' : 'text-bear'
}
