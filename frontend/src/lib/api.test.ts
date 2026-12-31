import { afterEach, describe, expect, it, vi } from 'vitest'
import { api } from './api'

describe('api error handling', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('returns parsed JSON on successful responses', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(JSON.stringify({ status: 'healthy', database: 'connected', version: '1.0.0' }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    )

    const result = await api.health()
    expect(result.status).toBe('healthy')
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })

  it('includes FastAPI detail text when present on error responses', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(JSON.stringify({ detail: '  Asset not found.  ' }), {
        status: 404,
        headers: { 'Content-Type': 'application/json' },
      }),
    )

    await expect(api.labelAsset(999, 'Router')).rejects.toThrow(
      'API request failed: 404: Asset not found.',
    )
  })

  it('ignores blank detail text and non-JSON error bodies', async () => {
    vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ detail: '   ' }), {
          status: 422,
          headers: { 'Content-Type': 'application/json' },
        }),
      )
      .mockResolvedValueOnce(
        new Response('Bad Gateway', {
          status: 502,
          headers: { 'Content-Type': 'text/plain' },
        }),
      )

    await expect(api.assets()).rejects.toThrow('API request failed: 422')
    await expect(api.overview()).rejects.toThrow('API request failed: 502')
  })
})
