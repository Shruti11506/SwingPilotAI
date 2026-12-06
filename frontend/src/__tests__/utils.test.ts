import { describe, expect, it } from 'vitest'
import { cn, formatDuration, formatNumber } from '@/lib/utils'

describe('formatNumber', () => {
  it('renders an em dash when there is no value', () => {
    expect(formatNumber(null)).toBe('—')
    expect(formatNumber(undefined)).toBe('—')
    expect(formatNumber(Number.NaN)).toBe('—')
  })

  it('formats real numbers', () => {
    expect(formatNumber(1234.5678)).toBe('1,234.57')
    expect(formatNumber(0)).toBe('0')
  })
})

describe('formatDuration', () => {
  it('handles missing values and scales units', () => {
    expect(formatDuration(null)).toBe('—')
    expect(formatDuration(42)).toBe('42s')
    expect(formatDuration(125)).toBe('2m 5s')
    expect(formatDuration(7325)).toBe('2h 2m')
  })
})

describe('cn', () => {
  it('merges conflicting tailwind classes last-wins', () => {
    expect(cn('px-2', 'px-3')).toBe('px-3')
  })
})
