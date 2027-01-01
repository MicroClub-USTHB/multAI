import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { apiJson, hasAccessToken, onSessionLost, refreshSession, setAccessToken } from './api'

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { headers: { 'Content-Type': 'application/json' }, status })

const authBody = {
  access_token: 'fresh',
  expires_in: 900,
  is_new_user: false,
  session_id: 's',
  user_id: 'u',
}

describe('api client', () => {
  const fetchMock = vi.fn<typeof fetch>()

  beforeEach(() => {
    vi.stubGlobal('fetch', fetchMock)
    setAccessToken(null)
  })

  afterEach(() => {
    vi.unstubAllGlobals()
    fetchMock.mockReset()
  })

  it('sends the access token as a Bearer header', async () => {
    setAccessToken('tok')
    fetchMock.mockResolvedValueOnce(json(200, { ok: true }))

    await apiJson('/user/auth/me')

    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/user/auth/me')
    expect(new Headers(init?.headers).get('Authorization')).toBe('Bearer tok')
  })

  it('refreshes once on 401, then retries with the new token', async () => {
    setAccessToken('stale')
    fetchMock
      .mockResolvedValueOnce(json(401, { detail: 'expired' }))
      .mockResolvedValueOnce(json(200, authBody))
      .mockResolvedValueOnce(json(200, { ok: true }))

    await expect(apiJson('/user/auth/me')).resolves.toEqual({ ok: true })

    const [refreshUrl, refreshInit] = fetchMock.mock.calls[1]
    expect(refreshUrl).toBe('/api/user/auth/web/refresh')
    expect(new Headers(refreshInit?.headers).get('X-Requested-With')).toBe('multai-pwa')
    expect(new Headers(fetchMock.mock.calls[2][1]?.headers).get('Authorization')).toBe(
      'Bearer fresh',
    )
  })

  it('reports a lost session when the refresh is refused', async () => {
    setAccessToken('stale')
    const lost = vi.fn()
    const unsubscribe = onSessionLost(lost)
    fetchMock
      .mockResolvedValueOnce(json(401, { detail: 'expired' }))
      .mockResolvedValueOnce(json(401, { detail: 'Invalid refresh token' }))

    await expect(apiJson('/user/auth/me')).rejects.toMatchObject({ status: 401 })
    expect(lost).toHaveBeenCalledOnce()
    expect(hasAccessToken()).toBe(false)
    unsubscribe()
  })

  it('keeps the session when the refresh fails without refusing it', async () => {
    setAccessToken('stale')
    const lost = vi.fn()
    const unsubscribe = onSessionLost(lost)
    fetchMock
      .mockResolvedValueOnce(json(401, { detail: 'expired' }))
      .mockResolvedValueOnce(json(500, {}))

    await expect(apiJson('/user/auth/me')).rejects.toMatchObject({ status: 500 })
    expect(lost).not.toHaveBeenCalled()
    expect(hasAccessToken()).toBe(true)
    unsubscribe()
  })

  it('shares one refresh between concurrent callers', async () => {
    fetchMock.mockResolvedValueOnce(json(200, authBody))

    const results = await Promise.all([refreshSession(), refreshSession(), refreshSession()])

    expect(results).toEqual([true, true, true])
    expect(fetchMock).toHaveBeenCalledOnce()
  })

  it('turns a FastAPI validation error into readable text', async () => {
    setAccessToken('tok')
    fetchMock.mockResolvedValueOnce(
      json(422, { detail: [{ msg: 'Value error, Password must contain at least one digit' }] }),
    )

    await expect(apiJson('/x')).rejects.toThrow('Password must contain at least one digit')
  })
})
