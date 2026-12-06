import { api } from '@/lib/api'
import { usePolledQuery } from './usePolledQuery'
import type { MarketOverview } from '@/types/market'

// Indian index data from this provider is end-of-day, so polling faster than
// this achieves nothing and risks a rate-limit block.
const MARKET_POLL_MS = Number(import.meta.env.VITE_MARKET_POLL_MS ?? 300000)

export function useMarketOverview() {
  return usePolledQuery<MarketOverview>(api.marketOverview, { intervalMs: MARKET_POLL_MS })
}

// Module-level so the reference stays stable across renders.
const fetchSnapshot = () => api.marketOverview(false)

/** Lighter call for the Overview dashboard: skips the breadth download. */
export function useMarketSnapshot() {
  return usePolledQuery<MarketOverview>(fetchSnapshot, { intervalMs: MARKET_POLL_MS })
}
