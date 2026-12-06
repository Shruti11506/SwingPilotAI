import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError } from '@/lib/api'

export interface QueryState<T> {
  data: T | null
  error: string | null
  loading: boolean
  /** True while refreshing in the background with data already on screen. */
  refreshing: boolean
  lastUpdated: Date | null
  refetch: () => void
}

/**
 * Small fetch-with-polling hook.
 *
 * Deliberately not a data-fetching library: Phase 1 has two endpoints. If
 * caching needs grow in later phases this is the single place to swap in
 * TanStack Query.
 */
export function usePolledQuery<T>(
  fetcher: () => Promise<T>,
  { intervalMs = 0, enabled = true }: { intervalMs?: number; enabled?: boolean } = {},
): QueryState<T> {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(enabled)
  const [refreshing, setRefreshing] = useState(false)
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null)
  const mounted = useRef(true)
  const hasData = useRef(false)

  const run = useCallback(async () => {
    if (hasData.current) setRefreshing(true)
    else setLoading(true)

    try {
      const result = await fetcher()
      if (!mounted.current) return
      setData(result)
      setError(null)
      hasData.current = true
      setLastUpdated(new Date())
    } catch (err) {
      if (!mounted.current) return
      setError(
        err instanceof ApiError
          ? err.message
          : err instanceof Error
            ? err.message
            : 'Unknown error',
      )
    } finally {
      if (mounted.current) {
        setLoading(false)
        setRefreshing(false)
      }
    }
    // fetcher is expected to be stable (module level api.* function)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [fetcher])

  useEffect(() => {
    mounted.current = true
    if (!enabled) return

    void run()
    if (intervalMs <= 0) return

    const timer = window.setInterval(() => void run(), intervalMs)
    return () => {
      window.clearInterval(timer)
    }
  }, [run, intervalMs, enabled])

  useEffect(
    () => () => {
      mounted.current = false
    },
    [],
  )

  return { data, error, loading, refreshing, lastUpdated, refetch: () => void run() }
}
