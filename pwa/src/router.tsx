import {
  createRootRoute,
  createRoute,
  createRouter,
  Navigate,
  Outlet,
} from '@tanstack/react-router'
import { useEffect, useState } from 'react'

import { FullScreenSpinner } from './components/ui'
import { UpdatePrompt } from './components/UpdatePrompt'
import { LoginPage } from './features/auth/LoginPage'
import { RegisterPage } from './features/auth/RegisterPage'
import { useSession } from './features/auth/session'
import { EnrollPage } from './features/enroll/EnrollPage'
import { HomePage } from './features/home/HomePage'
import { OnboardingPage } from './features/onboarding/OnboardingPage'
import { OfflineScreen, SplashScreen } from './features/splash/SplashScreen'
import { hasSeenOnboarding } from './lib/prefs'

/** SplashBloc waits 1.5 s before routing; the PWA also waits for the session check. */
const SPLASH_MIN_MS = 1500

function AppStart() {
  const { status } = useSession()
  const [minElapsed, setMinElapsed] = useState(false)
  const [done, setDone] = useState(false)

  useEffect(() => {
    const id = setTimeout(() => setMinElapsed(true), SPLASH_MIN_MS)
    return () => clearTimeout(id)
  }, [])

  // The splash only shows on cold start, not on later session reloads.
  const ready = minElapsed && status !== 'loading'
  useEffect(() => {
    if (ready) setDone(true)
  }, [ready])

  return done || ready ? <Outlet /> : <SplashScreen />
}

/**
 * Where a member may be, from their session (same routing as SplashBloc):
 *   first launch       -> /onboarding
 *   anonymous          -> /login, /register
 *   signed in, no face -> /enroll (the API refuses everything else until then)
 *   onboarded          -> the app
 */
function Gate({ area }: { area: 'app' | 'enroll' | 'public' }) {
  const { me, retry, status } = useSession()
  if (status === 'loading') return <FullScreenSpinner />
  if (status === 'error') return <OfflineScreen onRetry={retry} />
  const where = status === 'anonymous' ? 'public' : me?.is_onboarded ? 'app' : 'enroll'
  if (where === 'public' && !hasSeenOnboarding()) return <Navigate replace to="/onboarding" />
  if (where !== area) {
    return (
      <Navigate replace to={where === 'public' ? '/login' : where === 'enroll' ? '/enroll' : '/'} />
    )
  }
  return <Outlet />
}

const rootRoute = createRootRoute({
  component: () => (
    <>
      <UpdatePrompt />
      <AppStart />
    </>
  ),
})

const onboardingRoute = createRoute({
  component: OnboardingPage,
  getParentRoute: () => rootRoute,
  path: '/onboarding',
})

const publicRoute = createRoute({
  component: () => <Gate area="public" />,
  getParentRoute: () => rootRoute,
  id: 'public',
})
const loginRoute = createRoute({
  component: LoginPage,
  getParentRoute: () => publicRoute,
  path: '/login',
})
const registerRoute = createRoute({
  component: RegisterPage,
  getParentRoute: () => publicRoute,
  path: '/register',
})

const enrollGateRoute = createRoute({
  component: () => <Gate area="enroll" />,
  getParentRoute: () => rootRoute,
  id: 'enroll-gate',
})
const enrollRoute = createRoute({
  component: EnrollPage,
  getParentRoute: () => enrollGateRoute,
  path: '/enroll',
})

const appRoute = createRoute({
  component: () => <Gate area="app" />,
  getParentRoute: () => rootRoute,
  id: 'app',
})
const homeRoute = createRoute({
  component: HomePage,
  getParentRoute: () => appRoute,
  path: '/',
})

const routeTree = rootRoute.addChildren([
  onboardingRoute,
  publicRoute.addChildren([loginRoute, registerRoute]),
  enrollGateRoute.addChildren([enrollRoute]),
  appRoute.addChildren([homeRoute]),
])

export const router = createRouter({
  defaultNotFoundComponent: () => <Navigate replace to="/" />,
  routeTree,
  scrollRestoration: true,
})

declare module '@tanstack/react-router' {
  interface Register {
    router: typeof router
  }
}
