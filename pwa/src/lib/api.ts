/**
 * HTTP client for the member API (/api/user/*).
 *
 * Session model (see backend/app/router/mobile/web_auth.py):
 * - the refresh token lives in an httpOnly cookie that only /api/user/auth/web/*
 *   receives; JavaScript never sees it;
 * - the access token (15 min) lives in this module's memory only, and goes out as
 *   a Bearer header;
 * - a 401 triggers one refresh (shared by all requests in flight), then one retry.
 */

export const API_BASE = '/api'
export const CSRF_HEADER = { 'X-Requested-With': 'multai-pwa' } as const
export const NETWORK_ERROR = 'Please check your internet connection and try again.'

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

export type WebAuthResponse = {
  access_token: string
  expires_in: number
  is_new_user: boolean
  session_id: string
  user_id: string
}

let accessToken: null | string = null
let refreshInFlight: null | Promise<ApiError | null> = null
const sessionLostListeners = new Set<() => void>()

export function setAccessToken(token: null | string): void {
  accessToken = token
}

export function hasAccessToken(): boolean {
  return accessToken !== null
}

/** Called when the session is gone for good (refresh refused). */
export function onSessionLost(listener: () => void): () => void {
  sessionLostListeners.add(listener)
  return () => sessionLostListeners.delete(listener)
}

/** The refresh answers 401 or 403 when the session is over, and drops the cookie. */
const isRefusal = (failure: ApiError) => failure.status === 401 || failure.status === 403

/** Exchanges the refresh cookie for a new access token: null, or why there is none. */
function renewSession(): Promise<ApiError | null> {
  refreshInFlight ??= (async () => {
    try {
      const res = await fetch(`${API_BASE}/user/auth/web/refresh`, {
        method: 'POST',
        credentials: 'same-origin',
        headers: CSRF_HEADER,
      })
      if (!res.ok) {
        const failure = new ApiError(res.status, await errorMessage(res))
        if (isRefusal(failure)) setAccessToken(null)
        return failure
      }
      const body = (await res.json()) as WebAuthResponse
      setAccessToken(body.access_token)
      return null
    } catch {
      // Offline: keep whatever token we have, the caller will surface the error.
      return new ApiError(0, NETWORK_ERROR)
    } finally {
      refreshInFlight = null
    }
  })()
  return refreshInFlight
}

/** Whether there is a fresh access token now. Never throws. */
export async function refreshSession(): Promise<boolean> {
  return (await renewSession()) === null
}

/** Whether the server says this browser's session is over. Never throws. */
export async function isSessionOver(): Promise<boolean> {
  const failure = await renewSession()
  return failure !== null && isRefusal(failure)
}

/** Turns a FastAPI error body ({detail: string | ValidationError[]}) into text. */
export async function errorMessage(res: Response): Promise<string> {
  try {
    const body = (await res.json()) as { detail?: unknown }
    const detail = body.detail
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail) && detail.length > 0) {
      const first = detail[0] as { msg?: string }
      if (first.msg) return first.msg.replace(/^Value error, /, '')
    }
  } catch {
    // not JSON
  }
  // Fallbacks from the Flutter app's ErrorMapper (core/errors/error_mapper.dart).
  if (res.status === 403) return "You don't have permission to access this resource."
  if (res.status === 404) return 'The requested resource could not be found.'
  if (res.status === 422) return 'Please check your input and try again.'
  if (res.status === 429) return 'Please wait before trying again.'
  if (res.status >= 500) return 'Something went wrong on our servers. Please try again.'
  return 'Something went wrong. Please try again.'
}

type RequestOptions = Omit<RequestInit, 'body'> & {
  body?: BodyInit | object
}

/** Authenticated fetch that refreshes once on 401. Returns the raw Response. */
export async function apiFetch(path: string, options: RequestOptions = {}): Promise<Response> {
  const send = () => {
    const headers = new Headers(options.headers)
    let body = options.body as BodyInit | undefined
    if (
      options.body !== undefined &&
      !(options.body instanceof FormData) &&
      !(options.body instanceof Blob) &&
      typeof options.body === 'object'
    ) {
      headers.set('Content-Type', 'application/json')
      body = JSON.stringify(options.body)
    }
    if (accessToken) headers.set('Authorization', `Bearer ${accessToken}`)
    return fetch(`${API_BASE}${path}`, {
      ...options,
      body,
      credentials: 'same-origin',
      headers,
    })
  }

  let res: Response
  try {
    res = await send()
  } catch {
    throw new ApiError(0, NETWORK_ERROR)
  }

  if (res.status === 401) {
    const failure = await renewSession()
    if (failure) {
      // A refresh that only failed leaves the session alive: report the failure.
      if (!isRefusal(failure)) throw failure
      sessionLostListeners.forEach((listener) => listener())
      throw new ApiError(401, 'Please sign in to continue.')
    }
    res = await send()
  }
  return res
}

/** Authenticated JSON request; throws ApiError on any non-2xx answer. */
export async function apiJson<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const res = await apiFetch(path, options)
  if (!res.ok) throw new ApiError(res.status, await errorMessage(res))
  return (await res.json()) as T
}

/** Authenticated binary request (photo bytes, avatar). */
export async function apiBlob(path: string, signal?: AbortSignal): Promise<Blob> {
  const res = await apiFetch(path, { signal })
  if (!res.ok) throw new ApiError(res.status, await errorMessage(res))
  return res.blob()
}
