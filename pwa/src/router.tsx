import {
  createRootRoute,
  createRoute,
  createRouter,
  Navigate,
  Outlet,
} from '@tanstack/react-router'

import { Button, FullScreenSpinner } from './components/ui'
import { UpdatePrompt } from './components/UpdatePrompt'
import { LoginPage } from './features/auth/LoginPage'
import { RegisterPage } from './features/auth/RegisterPage'
import { useSession } from './features/auth/session'
import { EnrollPage } from './features/enroll/EnrollPage'
import { HomePage } from './features/home/HomePage'

function SessionError() {
  const { retry, signOut } = useSession()
  return (
    <div className="flex min-h-dvh flex-col items-center justify-center gap-4 px-8 text-center">
      <p className="text-muted">Impossible de charger ton compte. Vérifie ta connexion.</p>
      <Button onClick={retry}>Réessayer</Button>
      <Button onClick={() => void signOut()} variant="ghost">
        Se déconnecter
      </Button>
    </div>
  )
}

/**
 * Where a member may be, from their session:
 *   anonymous          -> /login, /register
 *   signed in, no face -> /enroll (the API refuses everything else until then)
 *   onboarded          -> the app
 */
function Gate({ area }: { area: 'app' | 'enroll' | 'public' }) {
  const { me, status } = useSession()
  if (status === 'loading') return <FullScreenSpinner />
  if (status === 'error') return <SessionError />
  const where = status === 'anonymous' ? 'public' : me?.is_onboarded ? 'app' : 'enroll'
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
      <Outlet />
    </>
  ),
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
