import { api } from '@/lib/api'
import { usePolledQuery } from './usePolledQuery'
import type { AppMeta, SystemHealth } from '@/types/api'

const HEALTH_POLL_MS = Number(import.meta.env.VITE_HEALTH_POLL_MS ?? 15000)

export function useSystemHealth() {
  return usePolledQuery<SystemHealth>(api.systemHealth, { intervalMs: HEALTH_POLL_MS })
}

export function useAppMeta() {
  // Metadata changes only on deploy, so it is fetched once.
  return usePolledQuery<AppMeta>(api.meta)
}
