import { useQuery } from '@tanstack/react-query'
import { Link, Outlet, useMatchRoute } from '@tanstack/react-router'
import { clsx } from 'clsx'
import {
  Bell,
  ChevronRight,
  ChevronsUpDown,
  CircleUser,
  House,
  Images,
  LogOut,
  type LucideIcon,
  PanelLeft,
  PartyPopper,
  ShieldCheck,
  UserRound,
} from 'lucide-react'
import { Fragment, type ReactNode, useEffect, useRef, useState } from 'react'

import { Avatar } from '../features/account/Avatar'
import { approvalsQuery } from '../features/approvals/api'
import { displayEmail } from '../features/auth/mcid'
import { useSession } from '../features/auth/session'
import { myEventsQuery } from '../features/events/api'
import { notificationsQuery, unreadCount } from '../features/notifications/api'
import { BrandLogoFull, BrandLogoMark } from './brand/BrandLogo'
import { Dialog } from './Dialog'
import { InstallHint } from './InstallHint'
import { Button } from './ui'

type To = '/' | '/account' | '/approvals' | '/events' | '/gallery' | '/notifications'

/** The four tabs, in Figma's nav bar order (ui / Nav). */
const TABS: { exact: boolean; icon: LucideIcon; label: string; to: To }[] = [
  { exact: true, icon: House, label: 'Home', to: '/' },
  { exact: false, icon: PartyPopper, label: 'Events', to: '/events' },
  { exact: false, icon: Images, label: 'Gallery', to: '/gallery' },
  { exact: false, icon: UserRound, label: 'Profile', to: '/account' },
]

const COLLAPSED_KEY = 'multai.sidebar_collapsed'

function readCollapsed(): boolean {
  try {
    return localStorage.getItem(COLLAPSED_KEY) === '1'
  } catch {
    return false
  }
}

/**
 * Signed-in layout. Phones get the mobile app's bottom tab bar. From `md` it is
 * the staff dashboard's layout (frontend/src/components/Layouts/MainLayout): a
 * dark sidebar framing an inset page, with a top bar holding the sidebar toggle
 * and breadcrumbs. Tablets get the sidebar as an icon rail; from `lg` it has
 * labels unless the member collapses it.
 */
export function AppShell() {
  const [collapsed, setCollapsed] = useState(readCollapsed)

  const toggle = () =>
    setCollapsed((value) => {
      try {
        localStorage.setItem(COLLAPSED_KEY, value ? '0' : '1')
      } catch {
        // ignore: the choice just won't be remembered
      }
      return !value
    })

  return (
    <div className="bg-background md:bg-sidebar flex min-h-dvh flex-col md:h-dvh md:flex-row md:overflow-hidden">
      <Sidebar wide={!collapsed} />
      <div className="bg-background md:border-border flex min-w-0 flex-1 flex-col md:m-2 md:ml-0 md:overflow-hidden md:rounded-2xl md:border md:shadow-sm">
        <TopBar onToggle={toggle} />
        <main
          className="pt-safe flex-1 pb-[calc(6.5rem+env(safe-area-inset-bottom))] md:overflow-y-auto md:pt-0 md:pb-0"
          data-scroll-restoration-id="app-main"
        >
          <div className="mx-auto w-full max-w-[1320px] md:p-4">
            <Outlet />
          </div>
        </main>
      </div>
      <InstallHint />
      <BottomTabs />
    </div>
  )
}

/**
 * Figma "nav bar": a floating white bar with a 16 px radius. The active tab is a
 * primary pill with its label; the others are icons. The pill width animates.
 */
function BottomTabs() {
  return (
    <nav
      aria-label="Main"
      className="pb-safe pointer-events-none fixed inset-x-0 bottom-0 z-20 px-4 md:hidden"
    >
      <ul className="bg-background border-border pointer-events-auto mx-auto mb-3 flex max-w-[362px] items-center justify-between gap-2 rounded-2xl border p-2 shadow-md">
        {TABS.map(({ exact, icon: Icon, label, to }) => (
          <li className="flex" key={to}>
            <Link
              activeOptions={{ exact }}
              aria-label={label}
              className={clsx(
                'text-primary flex h-12 items-center justify-center gap-2 rounded-xl px-[18px] text-sm font-medium',
                'transition-[background-color,color,box-shadow,padding] duration-300 ease-[cubic-bezier(0.2,0.8,0.2,1)] active:scale-95',
                'data-[status=active]:bg-primary data-[status=active]:text-primary-foreground',
                'data-[status=active]:shadow-[inset_0_0_22px_0_rgb(255_255_255/0.3),0_3px_2px_rgb(0_0_0/0.25)]',
              )}
              to={to}
            >
              {({ isActive }) => (
                <>
                  <Icon
                    aria-hidden
                    className="size-6 shrink-0"
                    fill={isActive && to === '/' ? 'currentColor' : 'none'}
                  />
                  <span
                    className={clsx(
                      'overflow-hidden whitespace-nowrap transition-[max-width,opacity] duration-300',
                      isActive ? 'max-w-20 opacity-100' : 'max-w-0 opacity-0',
                    )}
                  >
                    {label}
                  </span>
                </>
              )}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  )
}

/** The dashboard's sidebar: logo, a labelled menu, and the member at the bottom. */
function Sidebar({ wide }: { wide: boolean }) {
  const notifications = useQuery(notificationsQuery())
  const pending = useQuery(approvalsQuery('pending'))
  const unread = unreadCount(notifications.data)
  const waiting = pending.data?.length ?? 0
  // Labels show from `lg`, and only while the sidebar is not collapsed.
  const label = wide ? 'lg:block' : ''

  return (
    <aside
      aria-label="Main"
      className={clsx(
        'bg-sidebar hidden shrink-0 flex-col p-3 transition-[width] duration-200 ease-linear md:flex',
        wide ? 'w-[4.5rem] lg:w-64' : 'w-[4.5rem]',
      )}
    >
      <Link
        aria-label="MultiAI home"
        className={clsx(
          'hover:bg-sidebar-accent flex h-12 items-center justify-center rounded-md px-2 transition-colors',
          wide && 'lg:justify-start',
        )}
        to="/"
      >
        <img
          alt=""
          className={clsx('size-8 rounded-lg', wide && 'lg:hidden')}
          src={`${import.meta.env.BASE_URL}pwa-192x192.png`}
        />
        <BrandLogoFull className={clsx('hidden h-7 w-auto px-1', label)} />
      </Link>

      <nav className="mt-2 flex flex-1 flex-col overflow-y-auto">
        <GroupLabel className={label}>Menu</GroupLabel>
        <ul className="space-y-1">
          {TABS.map((tab) => (
            <li key={tab.to}>
              <SidebarLink {...tab} wide={wide} />
            </li>
          ))}
        </ul>
        <GroupLabel className={clsx('mt-4', label)}>For you</GroupLabel>
        <div
          aria-hidden
          className={clsx('bg-sidebar-border mx-2 my-3 h-px', wide && 'lg:hidden')}
        />
        <ul className="space-y-1">
          <li>
            <SidebarLink
              badge={unread}
              exact={false}
              icon={Bell}
              label="Notifications"
              to="/notifications"
              wide={wide}
            />
          </li>
          <li>
            <SidebarLink
              badge={waiting}
              exact={false}
              icon={ShieldCheck}
              label="Approvals"
              to="/approvals"
              wide={wide}
            />
          </li>
        </ul>
      </nav>

      <NavUser wide={wide} />
    </aside>
  )
}

function GroupLabel({ children, className }: { children: string; className?: string }) {
  return (
    <p
      className={clsx(
        'text-foreground/70 hidden h-8 items-center px-2 text-[11px] leading-8 font-medium tracking-[0.14em] uppercase',
        className,
      )}
    >
      {children}
    </p>
  )
}

function SidebarLink({
  badge,
  exact,
  icon: Icon,
  label,
  to,
  wide,
}: {
  badge?: number
  exact: boolean
  icon: LucideIcon
  label: string
  to: To
  wide: boolean
}) {
  return (
    <Link
      activeOptions={{ exact }}
      aria-label={badge ? `${label}, ${badge} new` : label}
      className={clsx(
        'group hover:bg-sidebar-accent text-foreground relative flex h-11 items-center justify-center gap-3 rounded-xl px-3 text-sm font-medium transition-colors',
        'data-[status=active]:bg-primary data-[status=active]:text-primary-foreground data-[status=active]:shadow-[inset_0_0_22px_0_rgb(255_255_255/0.3)]',
        wide && 'lg:justify-start',
      )}
      search={to === '/approvals' ? {} : undefined}
      title={label}
      to={to}
    >
      <Icon aria-hidden className="size-5 shrink-0" />
      <span className={clsx('hidden flex-1 truncate', wide && 'lg:block')}>{label}</span>
      {badge ? (
        <span
          className={clsx(
            'bg-primary text-primary-foreground group-data-[status=active]:bg-primary-foreground group-data-[status=active]:text-primary absolute top-0.5 right-1 min-w-[18px] rounded-full px-1.5 text-center text-[10px] leading-[18px] font-semibold tabular-nums',
            wide && 'lg:static lg:text-xs',
          )}
        >
          {badge > 99 ? '99+' : badge}
        </span>
      ) : null}
    </Link>
  )
}

/** The member at the foot of the sidebar, with a menu (nav-user.tsx of the dashboard). */
function NavUser({ wide }: { wide: boolean }) {
  const { me, signOut } = useSession()
  const [open, setOpen] = useState(false)
  const [signingOut, setSigningOut] = useState(false)
  const box = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!open) return
    const onPointer = (event: PointerEvent) => {
      if (!box.current?.contains(event.target as Node)) setOpen(false)
    }
    const onKey = (event: KeyboardEvent) => event.key === 'Escape' && setOpen(false)
    document.addEventListener('pointerdown', onPointer)
    window.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('pointerdown', onPointer)
      window.removeEventListener('keydown', onKey)
    }
  }, [open])

  return (
    <div className="relative" ref={box}>
      <button
        aria-expanded={open}
        aria-haspopup="menu"
        aria-label="Account menu"
        className={clsx(
          'hover:bg-sidebar-accent aria-expanded:bg-sidebar-accent flex h-12 w-full items-center justify-center gap-2 rounded-md p-2 text-left text-sm transition-colors',
          wide && 'lg:justify-start',
        )}
        onClick={() => setOpen((value) => !value)}
        type="button"
      >
        <Avatar className="size-8 shrink-0 text-xs" user={me} />
        <span className={clsx('hidden min-w-0 flex-1 leading-tight', wide && 'lg:grid')}>
          <span className="truncate font-medium">{me?.name || 'Your account'}</span>
          <span className="text-muted-foreground truncate text-xs">{displayEmail(me?.email)}</span>
        </span>
        <ChevronsUpDown className={clsx('hidden size-4 shrink-0', wide && 'lg:block')} />
      </button>

      {open ? (
        <div
          className={clsx(
            'bg-card border-border absolute bottom-0 left-full z-30 ml-2 w-56 animate-[rise-in_150ms_ease-out] rounded-lg border p-1 shadow-xl',
            wide && 'lg:bottom-full lg:left-0 lg:mb-2 lg:ml-0 lg:w-full',
          )}
          role="menu"
        >
          <div className="flex items-center gap-2 px-2 py-1.5">
            <Avatar className="size-8 shrink-0 text-xs" user={me} />
            <div className="grid min-w-0 text-sm leading-tight">
              <span className="truncate font-medium">{me?.name || 'Your account'}</span>
              <span className="text-muted-foreground truncate text-xs">
                {displayEmail(me?.email)}
              </span>
            </div>
          </div>
          <div className="bg-border -mx-1 my-1 h-px" />
          <Link
            className="hover:bg-accent flex items-center gap-2 rounded-md px-2 py-1.5 text-sm"
            onClick={() => setOpen(false)}
            role="menuitem"
            to="/account"
          >
            <CircleUser className="size-4" />
            Account
          </Link>
          <button
            className="text-destructive hover:bg-destructive/10 flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left text-sm"
            onClick={() => {
              setOpen(false)
              setSigningOut(true)
            }}
            role="menuitem"
            type="button"
          >
            <LogOut className="size-4" />
            Sign out
          </button>
        </div>
      ) : null}

      {signingOut ? (
        <Dialog
          description="You'll need your e-mail and password to sign back in."
          footer={
            <>
              <Button onClick={() => setSigningOut(false)} variant="outline">
                Cancel
              </Button>
              <Button onClick={() => void signOut()} variant="destructive">
                Sign out
              </Button>
            </>
          }
          onClose={() => setSigningOut(false)}
          title="Sign out?"
        />
      ) : null}
    </div>
  )
}

/** The dashboard's top bar (multi-header.tsx): sidebar toggle, breadcrumbs, a pill. */
function TopBar({ onToggle }: { onToggle: () => void }) {
  const crumbs = useBreadcrumbs()
  return (
    <header className="border-border/60 hidden h-14 shrink-0 items-center justify-between gap-2 border-b px-4 md:flex">
      <div className="flex min-w-0 items-center gap-2">
        <button
          aria-label="Toggle sidebar"
          className="hover:bg-accent -ml-1 hidden size-7 items-center justify-center rounded-md transition-colors lg:flex"
          onClick={onToggle}
          title="Toggle sidebar"
          type="button"
        >
          <PanelLeft className="size-4" />
        </button>
        <span aria-hidden className="bg-border mr-2 hidden h-4 w-px lg:block" />
        <nav aria-label="Breadcrumb" className="min-w-0">
          <ol className="text-muted-foreground flex items-center gap-1.5 text-sm">
            {crumbs.map((crumb, index) => (
              <Fragment key={crumb.label}>
                {index > 0 ? <ChevronRight aria-hidden className="size-3.5 shrink-0" /> : null}
                <li className="min-w-0 truncate">
                  {crumb.to ? (
                    <Link className="hover:text-foreground transition-colors" to={crumb.to}>
                      {crumb.label}
                    </Link>
                  ) : (
                    <span aria-current="page" className="text-foreground">
                      {crumb.label}
                    </span>
                  )}
                </li>
              </Fragment>
            ))}
          </ol>
        </nav>
      </div>
      <span className="border-border bg-card text-muted-foreground hidden rounded-full border px-3 py-1 text-xs font-medium sm:inline-flex">
        Member app
      </span>
    </header>
  )
}

type Crumb = { label: string; to?: To }

function useBreadcrumbs(): Crumb[] {
  const matchRoute = useMatchRoute()
  const events = useQuery(myEventsQuery())
  const event = matchRoute({ to: '/events/$eventId' })
  if (event) {
    const name = events.data?.find((e) => e.id === event.eventId)?.name
    return [{ label: 'Events', to: '/events' }, { label: name ?? 'Event' }]
  }
  const pages: [To, string][] = [
    ['/gallery', 'Gallery'],
    ['/events', 'Events'],
    ['/account', 'Account'],
    ['/notifications', 'Notifications'],
    ['/approvals', 'Photo approvals'],
  ]
  const page = pages.find(([to]) => matchRoute({ to }))
  return page ? [{ label: page[1] }] : [{ label: 'Home' }]
}

/**
 * The page banner of every dashboard page (frontend/src/components/PageHeader.tsx):
 * the login screen's navy brand side as a panel. Wider screens only.
 */
export function PageBanner({
  actions,
  description,
  eyebrow = 'Member app',
  title,
}: {
  actions?: ReactNode
  description?: ReactNode
  eyebrow?: ReactNode
  title: string
}) {
  return (
    <section className="relative hidden overflow-hidden rounded-3xl border border-white/10 bg-gradient-to-br from-[#00012C] via-[#070A4D] to-[#2B31A8] px-8 py-8 text-[#F9FAFF] md:block md:px-10 md:py-10">
      <BrandLogoMark className="pointer-events-none absolute -right-10 -bottom-16 h-[260px] w-auto opacity-[0.18]" />
      <div className="relative flex flex-col gap-6 md:flex-row md:items-end md:justify-between">
        <div className="min-w-0 space-y-4">
          {typeof eyebrow === 'string' ? (
            <span className="inline-flex rounded-full border border-[#D9DDFF]/20 px-3 py-1 text-xs font-medium text-[#D9DDFF]/70">
              {eyebrow}
            </span>
          ) : (
            eyebrow
          )}
          <h1 className="text-[clamp(1.8rem,3vw,2.5rem)] leading-[1.05] font-semibold tracking-[-0.035em]">
            {title}
          </h1>
          {description ? (
            <p className="max-w-md text-base leading-relaxed text-[#D9DDFF]/60">{description}</p>
          ) : null}
        </div>
        {actions ? <div className="flex shrink-0 flex-wrap gap-2">{actions}</div> : null}
      </div>
    </section>
  )
}

/** Title row at the top of a tab on a phone; the dashboard's banner on wider screens. */
export function PageHeader({
  action,
  subtitle,
  title,
}: {
  action?: ReactNode
  subtitle?: string
  title: string
}) {
  return (
    <>
      <header className="flex items-end justify-between gap-4 px-6 pt-6 pb-4 md:hidden">
        <div className="min-w-0">
          <h1 className="text-[1.75rem] leading-tight font-semibold tracking-[-0.03em]">{title}</h1>
          {subtitle ? <p className="text-muted-foreground mt-1 text-sm">{subtitle}</p> : null}
        </div>
        {action}
      </header>
      <div className="hidden px-6 pt-6 pb-6 md:block">
        <PageBanner actions={action} description={subtitle} title={title} />
      </div>
    </>
  )
}
