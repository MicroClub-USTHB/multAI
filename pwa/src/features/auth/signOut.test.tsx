import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { hasAccessToken, setAccessToken } from '../../lib/api'
import { SessionProvider, useSession } from './session'

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { headers: { 'Content-Type': 'application/json' }, status })

const session = () =>
  json(200, {
    access_token: 'token',
    expires_in: 900,
    is_new_user: false,
    session_id: 's',
    user_id: 'u',
  })
const done = () => json(200, { message: 'Logged out successfully' })
const offline = () => {
  throw new TypeError('Failed to fetch')
}

type Answer = () => Response

/** What the server answers next on each route; the last answer repeats. */
let logout: Answer[]
let refresh: Answer[]

const next = (answers: Answer[]) => (answers.length > 1 ? answers.shift()! : answers[0])()

/** Stands in for the two "log out" buttons of the app. */
function Member() {
  const { signOut, status } = useSession()
  return (
    <button data-testid="status" onClick={() => void signOut()} type="button">
      {status}
    </button>
  )
}

const status = () => screen.getByTestId('status').textContent
const dialog = () => screen.findByRole('dialog')
const press = (name: string) => fireEvent.click(screen.getByRole('button', { name }))

async function signOut() {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <SessionProvider>
        <Member />
      </SessionProvider>
    </QueryClientProvider>,
  )
  await vi.waitFor(() => expect(status()).toBe('authenticated'))
  fireEvent.click(screen.getByTestId('status'))
}

const expectSignedOut = async () => {
  await vi.waitFor(() => expect(status()).toBe('anonymous'))
  expect(screen.queryByRole('dialog')).toBeNull()
  expect(hasAccessToken()).toBe(false)
}

const expectStillSignedIn = async (reason: string) => {
  expect((await dialog()).textContent).toContain(`You're still signed in. ${reason}`)
  expect(status()).toBe('authenticated')
  expect(hasAccessToken()).toBe(true)
}

const OFFLINE = 'Please check your internet connection and try again.'
const SERVER = 'Something went wrong on our servers. Please try again.'

describe('signing out', () => {
  beforeEach(() => {
    setAccessToken(null)
    logout = [done]
    refresh = [session]
    vi.stubGlobal('fetch', async (url: string) => {
      if (url.endsWith('/web/refresh')) return next(refresh)
      if (url.endsWith('/web/logout')) return next(logout)
      return json(200, { devices: [], sessions: null, user: { email: 'a@b.c', id: 'u' } })
    })
  })

  afterEach(() => {
    cleanup()
    vi.unstubAllGlobals()
  })

  it('signs out when the server ends the session', async () => {
    await signOut()

    await expectSignedOut()
  })

  it('stays signed in when offline, and signs out on a retry', async () => {
    logout = [offline, done]
    await signOut()

    await expectStillSignedIn(OFFLINE)
    press('Try again')

    await expectSignedOut()
  })

  it('stays signed in when the server fails, and can be dismissed', async () => {
    logout = [() => json(500, {})]
    await signOut()

    await expectStillSignedIn(SERVER)
    press('Cancel')

    expect(screen.queryByRole('dialog')).toBeNull()
    expect(status()).toBe('authenticated')
  })

  it.each([
    ['fails', () => json(500, {}), SERVER],
    ['is rate limited', () => json(429, { detail: 'Too many requests' }), 'Too many requests'],
    ['is unreachable', offline, OFFLINE],
  ])('stays signed in when the token has expired and the refresh %s', async (_, answer, why) => {
    refresh = [session, answer]
    logout = [() => json(401, { detail: 'Token expired' })]
    await signOut()

    await expectStillSignedIn(why)
  })

  it('counts a session the server no longer has as signed out', async () => {
    refresh = [session, () => json(401, { detail: 'Session not found' })]
    logout = [() => json(401, { detail: 'Session not found' })]
    await signOut()

    await expectSignedOut()
  })

  it('counts a blocked account, which cannot refresh either, as signed out', async () => {
    refresh = [session, () => json(403, { detail: 'User is blocked' })]
    logout = [() => json(403, { detail: 'User is blocked' })]
    await signOut()

    await expectSignedOut()
  })

  it('stays signed in on a 403 while the session can still be refreshed', async () => {
    logout = [() => json(403, { detail: 'Missing X-Requested-With header' })]
    await signOut()

    await expectStillSignedIn('Missing X-Requested-With header')
  })
})
