import {
  createRootRoute,
  createRoute,
  createRouter,
  Navigate,
  Outlet,
} from '@tanstack/react-router'
import { lazy, Suspense, useEffect, useState, type ComponentType } from 'react'

import { AppShell } from './components/AppShell'
import { FullScreenSpinner } from './components/ui'
import { UpdatePrompt } from './components/UpdatePrompt'
import { useSession } from './features/auth/session'
import { OfflineScreen, SplashScreen } from './features/splash/SplashScreen'
import { hasSeenOnboarding } from './lib/prefs'

// Pages load on demand: the first screen only ships its own code.
const AccountPage = lazy(() =>
  import('./features/account/AccountPage').then((m) => ({ default: m.AccountPage })),
)
const ApprovalsPage = lazy(() =>
  import('./features/approvals/ApprovalsPage').then((m) => ({ default: m.ApprovalsPage })),
)
const LoginPage = lazy(() =>
  import('./features/auth/LoginPage').then((m) => ({ default: m.LoginPage })),
)
const RegisterPage = lazy(() =>
  import('./features/auth/RegisterPage').then((m) => ({ default: m.RegisterPage })),
)
const EnrollPage = lazy(() =>
  import('./features/enroll/EnrollPage').then((m) => ({ default: m.EnrollPage })),
)
const EventPage = lazy(() =>
  import('./features/events/EventPage').then((m) => ({ default: m.EventPage })),
)
const EventsPage = lazy(() =>
  import('./features/events/EventsPage').then((m) => ({ default: m.EventsPage })),
)
const HomePage = lazy(() =>
  import('./features/events/HomePage').then((m) => ({ default: m.HomePage })),
)
const NotificationsPage = lazy(() =>
  import('./features/notifications/NotificationsPage').then((m) => ({
    default: m.NotificationsPage,
  })),
)
const OnboardingPage = lazy(() =>
  import('./features/onboarding/OnboardingPage').then((m) => ({ default: m.OnboardingPage })),
)
const GalleryPage = lazy(() =>
  import('./features/photos/GalleryPage').then((m) => ({ default: m.GalleryPage })),
)

/** A lazily loaded page, with the app spinner while its chunk arrives. */
const page = (Component: ComponentType) => () => (
  <Suspense fallback={<FullScreenSpinner />}>
    <Component />
  </Suspense>
)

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
  component: page(OnboardingPage),
  getParentRoute: () => rootRoute,
  path: '/onboarding',
})

const publicRoute = createRoute({
  component: () => <Gate area="public" />,
  getParentRoute: () => rootRoute,
  id: 'public',
})
const loginRoute = createRoute({
  component: page(LoginPage),
  getParentRoute: () => publicRoute,
  path: '/login',
  // Set by the backend when sign-in with MCID did not go through.
  validateSearch: (search: Record<string, unknown>): { mcid_error?: string } =>
    typeof search.mcid_error === 'string' ? { mcid_error: search.mcid_error } : {},
})
const registerRoute = createRoute({
  component: page(RegisterPage),
  getParentRoute: () => publicRoute,
  path: '/register',
})

const enrollGateRoute = createRoute({
  component: () => <Gate area="enroll" />,
  getParentRoute: () => rootRoute,
  id: 'enroll-gate',
})
const enrollRoute = createRoute({
  component: page(EnrollPage),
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
  component: () => (
    <Suspense fallback={<FullScreenSpinner />}>
      <EnrollPage retake />
    </Suspense>
  ),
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
  component: page(HomePage),
  getParentRoute: () => shellRoute,
  path: '/',
})
const galleryRoute = createRoute({
  component: page(GalleryPage),
  getParentRoute: () => shellRoute,
  path: '/gallery',
})
const eventsRoute = createRoute({
  component: page(EventsPage),
  getParentRoute: () => shellRoute,
  path: '/events',
})
const eventRoute = createRoute({
  component: page(EventPage),
  getParentRoute: () => shellRoute,
  path: '/events/$eventId',
})
const accountRoute = createRoute({
  component: page(AccountPage),
  getParentRoute: () => shellRoute,
  path: '/account',
})

const notificationsRoute = createRoute({
  component: page(NotificationsPage),
  getParentRoute: () => shellRoute,
  path: '/notifications',
})
const approvalsRoute = createRoute({
  component: page(ApprovalsPage),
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
  // Pages cross-fade, and an event's cover and title morph into its page
  // (styles.css: view transitions). Browsers without the API just switch.
  defaultViewTransition: true,
  defaultNotFoundComponent: () => <Navigate replace to="/" />,
  routeTree,
  scrollRestoration: true,
})

declare module '@tanstack/react-router' {
  interface Register {
    router: typeof router
  }
}
