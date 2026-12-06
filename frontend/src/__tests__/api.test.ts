import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, api } from '@/lib/api'

afterEach(() => {
  vi.restoreAllMocks()
})

describe('api client', () => {
  it('requests the versioned health endpoint', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ status: 'ok' }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    )
    vi.stubGlobal('fetch', fetchMock)

    await api.health()

    expect(fetchMock).toHaveBeenCalledTimes(1)
    expect(String(fetchMock.mock.calls[0][0])).toContain('/api/v1/health')
  })

  it('surfaces backend error details instead of swallowing them', async () => {
    // A Response body can only be read once, so build a fresh one per call:
    // mockResolvedValue would hand back the same consumed object.
    vi.stubGlobal(
      'fetch',
      vi.fn(() =>
        Promise.resolve(
          new Response(JSON.stringify({ detail: 'database exploded' }), {
            status: 500,
            headers: { 'Content-Type': 'application/json' },
          }),
        ),
      ),
    )

    const error = await api.systemHealth().catch((e: unknown) => e)

    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).message).toMatch(/database exploded/)
    expect((error as ApiError).status).toBe(500)
    expect((error as ApiError).path).toBe('/health/system')
  })

  it('reports network failures as ApiError', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    await expect(api.meta()).rejects.toThrow(/Failed to fetch/)
  })
})
