import { useQuery, useQueryClient } from '@tanstack/react-query'
import { createContext, type ReactNode, use, useCallback, useEffect, useState } from 'react'

import { hasAccessToken, onSessionLost, refreshSession } from '../../lib/api'
import { clearThumbnails } from '../photos/thumbnails'
import { fetchMe, logout as apiLogout, type Me, meKey } from './api'

type SessionStatus = 'anonymous' | 'authenticated' | 'error' | 'loading'

type SessionValue = {
  /** Forgets everything of the member on this device, once their session is gone. */
  forget: () => void
  me: Me['user'] | null
  /** Retries loading the profile after a network/server error. */
  retry: () => void
  /** Call after login/register succeeded (the access token is already set). */
  signedIn: () => Promise<void>
  signOut: () => Promise<void>
  status: SessionStatus
}

const SessionContext = createContext<null | SessionValue>(null)

export function SessionProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient()
  const [hasToken, setHasToken] = useState<boolean | null>(null)

  // On start, the refresh cookie (if any) is the only trace of a session.
  useEffect(() => {
    let alive = true
    refreshSession().then((ok) => alive && setHasToken(ok))
    return () => {
      alive = false
    }
  }, [])

  const reset = useCallback(() => {
    setHasToken(false)
    queryClient.clear()
    clearThumbnails()
  }, [queryClient])

  useEffect(() => onSessionLost(reset), [reset])

  const meQuery = useQuery({
    enabled: hasToken === true,
    queryFn: fetchMe,
    queryKey: meKey,
    staleTime: 60_000,
  })

  const signedIn = useCallback(async () => {
    setHasToken(hasAccessToken())
    await queryClient.invalidateQueries({ queryKey: meKey })
  }, [queryClient])

  const signOut = useCallback(async () => {
    try {
      await apiLogout()
    } finally {
      reset()
    }
  }, [reset])

  const status: SessionStatus =
    hasToken === null || (hasToken && meQuery.isPending)
      ? 'loading'
      : hasToken && meQuery.data
        ? 'authenticated'
        : hasToken && meQuery.isError
          ? 'error'
          : 'anonymous'

  return (
    <SessionContext
      value={{
        forget: reset,
        me: meQuery.data?.user ?? null,
        retry: () => void meQuery.refetch(),
        signedIn,
        signOut,
        status,
      }}
    >
      {children}
    </SessionContext>
  )
}

export function useSession(): SessionValue {
  const value = use(SessionContext)
  if (!value) throw new Error('useSession must be used inside <SessionProvider>')
  return value
}
