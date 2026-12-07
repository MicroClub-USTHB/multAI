import {
  createRootRoute,
  createRoute,
  createRouter,
  Navigate,
  Outlet,
} from '@tanstack/react-router'
import { useEffect, useState } from 'react'

import { AppShell } from './components/AppShell'
import { FullScreenSpinner } from './components/ui'
import { UpdatePrompt } from './components/UpdatePrompt'
import { AccountPage } from './features/account/AccountPage'
import { ApprovalsPage } from './features/approvals/ApprovalsPage'
import { LoginPage } from './features/auth/LoginPage'
import { RegisterPage } from './features/auth/RegisterPage'
import { useSession } from './features/auth/session'
import { EnrollPage } from './features/enroll/EnrollPage'
import { EventPage } from './features/events/EventPage'
import { EventsPage } from './features/events/EventsPage'
import { HomePage } from './features/events/HomePage'
import { NotificationsPage } from './features/notifications/NotificationsPage'
import { OnboardingPage } from './features/onboarding/OnboardingPage'
import { GalleryPage } from './features/photos/GalleryPage'
import { OfflineScreen, SplashScreen } from './features/splash/SplashScreen'
import { hasSeenOnboarding } from './lib/prefs'

/** The splash stays at least this long (one hop of the mascot), and until the session is known. */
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
 * Where a member may be, from their session:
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
  // Set by the backend when sign-in with MCID did not go through.
  validateSearch: (search: Record<string, unknown>): { mcid_error?: string } =>
    typeof search.mcid_error === 'string' ? { mcid_error: search.mcid_error } : {},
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
// Full screen, without the tab bar, like the first enrolment.
const retakeFaceRoute = createRoute({
  component: () => <EnrollPage retake />,
  getParentRoute: () => appRoute,
  path: '/retake-face',
})
// Signed-in area: the tab bar layout and its pages.
const shellRoute = createRoute({
  component: AppShell,
  getParentRoute: () => appRoute,
  id: 'shell',
})
const homeRoute = createRoute({
  component: HomePage,
  getParentRoute: () => shellRoute,
  path: '/',
})
const galleryRoute = createRoute({
  component: GalleryPage,
  getParentRoute: () => shellRoute,
  path: '/gallery',
})
const eventsRoute = createRoute({
  component: EventsPage,
  getParentRoute: () => shellRoute,
  path: '/events',
})
const eventRoute = createRoute({
  component: EventPage,
  getParentRoute: () => shellRoute,
  path: '/events/$eventId',
})
const accountRoute = createRoute({
  component: AccountPage,
  getParentRoute: () => shellRoute,
  path: '/account',
})

const notificationsRoute = createRoute({
  component: NotificationsPage,
  getParentRoute: () => shellRoute,
  path: '/notifications',
})
const approvalsRoute = createRoute({
  component: ApprovalsPage,
  getParentRoute: () => shellRoute,
  path: '/approvals',
  validateSearch: (search: Record<string, unknown>): { photoId?: string } =>
    typeof search.photoId === 'string' ? { photoId: search.photoId } : {},
})

const routeTree = rootRoute.addChildren([
  onboardingRoute,
  publicRoute.addChildren([loginRoute, registerRoute]),
  enrollGateRoute.addChildren([enrollRoute]),
  appRoute.addChildren([
    shellRoute.addChildren([
      homeRoute,
      galleryRoute,
      eventsRoute,
      eventRoute,
      accountRoute,
      notificationsRoute,
      approvalsRoute,
    ]),
    retakeFaceRoute,
  ]),
])

export const router = createRouter({
  basepath: import.meta.env.BASE_URL,
  defaultNotFoundComponent: () => <Navigate replace to="/" />,
  routeTree,
  scrollRestoration: true,
})

declare module '@tanstack/react-router' {
  interface Register {
    router: typeof router
  }
}
