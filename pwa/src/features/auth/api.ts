import {
  API_BASE,
  ApiError,
  apiFetch,
  apiJson,
  CSRF_HEADER,
  errorMessage,
  isSessionOver,
  NETWORK_ERROR,
  setAccessToken,
  type WebAuthResponse,
} from '../../lib/api'
import { deviceFields } from '../../lib/device'

export type MeUser = {
  avatar_url: null | string
  email: string
  /** False for an account that only signs in with MCID. */
  has_password: boolean
  id: string
  is_onboarded: boolean
  name: null | string
}

/** A browser or phone used with the account; `signed_in` while it holds a live session. */
export type Device = { device_name: string; device_type: string; id: string; signed_in: boolean }

export type Me = {
  devices: Device[]
  sessions: { device_id: string; last_active: string } | null
  user: MeUser
}

export type Credentials = { email: string; password: string }

export type RegisterResult = { email: string; kind: 'otp' } | { kind: 'signed-in' }

export const meKey = ['me'] as const

/** Anonymous POST to /user/auth/web/*: the answer may set the refresh cookie. */
async function authPost<T>(path: string, body: object): Promise<T> {
  let res: Response
  try {
    res = await fetch(`${API_BASE}/user/auth/web${path}`, {
      body: JSON.stringify(body),
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', ...CSRF_HEADER },
      method: 'POST',
    })
  } catch {
    throw new ApiError(0, NETWORK_ERROR)
  }
  if (!res.ok) throw new ApiError(res.status, await errorMessage(res))
  return (await res.json()) as T
}

export async function login(credentials: Credentials): Promise<void> {
  const res = await authPost<WebAuthResponse>('/login', { ...credentials, ...deviceFields() })
  setAccessToken(res.access_token)
}

export async function register(credentials: Credentials): Promise<RegisterResult> {
  const res = await authPost<WebAuthResponse | { email: string; status: string }>('/register', {
    ...credentials,
    ...deviceFields(),
  })
  if ('access_token' in res) {
    setAccessToken(res.access_token)
    return { kind: 'signed-in' }
  }
  return { email: res.email, kind: 'otp' }
}

export async function verifyRegistration(credentials: Credentials, otp: string): Promise<void> {
  const res = await authPost<WebAuthResponse>('/register/verify', {
    ...credentials,
    ...deviceFields(),
    otp,
  })
  setAccessToken(res.access_token)
}

export function resendOtp(email: string): Promise<unknown> {
  return apiJson('/user/auth/register/resend-otp', { body: { email }, method: 'POST' })
}

/** Throws, and keeps the access token, unless the session is over on the server. */
export async function logout(): Promise<void> {
  try {
    const res = await apiFetch('/user/auth/web/logout', { headers: CSRF_HEADER, method: 'POST' })
    // A blocked account is refused here: signed out only if the refresh is refused too.
    if (!res.ok && !(res.status === 403 && (await isSessionOver()))) {
      throw new ApiError(res.status, await errorMessage(res))
    }
  } catch (error) {
    // apiFetch gives up with a 401 when the refresh is refused: already signed out.
    const alreadyOut = error instanceof ApiError && error.status === 401
    if (!alreadyOut) throw error
  }
  setAccessToken(null)
}

export function fetchMe(): Promise<Me> {
  return apiJson<Me>('/user/auth/me')
}
