import { Link, Outlet } from '@tanstack/react-router'
import { clsx } from 'clsx'
import { CalendarDays, CircleUser, House, Images, type LucideIcon } from 'lucide-react'

import { InstallHint } from './InstallHint'

/** The four tabs of the mobile app (core/constants/nav_items.dart). */
const TABS: {
  exact: boolean
  icon: LucideIcon
  label: string
  to: '/' | '/account' | '/events' | '/gallery'
}[] = [
  { exact: true, icon: House, label: 'Home', to: '/' },
  { exact: false, icon: Images, label: 'Gallery', to: '/gallery' },
  { exact: false, icon: CalendarDays, label: 'Events', to: '/events' },
  { exact: false, icon: CircleUser, label: 'Account', to: '/account' },
]

/** Signed-in layout: the page, then a bottom tab bar styled like the web sidebar. */
export function AppShell() {
  return (
    <div className="app-dots-dark bg-background flex min-h-dvh flex-col">
      <main className="pt-safe flex-1 pb-[calc(4.5rem+env(safe-area-inset-bottom))]">
        <Outlet />
      </main>
      <InstallHint />
      <nav
        aria-label="Main"
        className="border-border bg-background/90 pb-safe fixed inset-x-0 bottom-0 z-20 mx-auto max-w-[480px] border-t backdrop-blur-md"
      >
        <ul className="grid h-16 grid-cols-4">
          {TABS.map(({ exact, icon: Icon, label, to }) => (
            <li key={to}>
              <Link
                activeOptions={{ exact }}
                className="text-muted-foreground flex h-full flex-col items-center justify-center gap-1 text-[11px] font-medium"
                to={to}
              >
                {({ isActive }) => (
                  <>
                    <span
                      className={clsx(
                        'flex h-7 w-12 items-center justify-center rounded-full transition-colors',
                        isActive && 'bg-lavender/15 text-lavender',
                      )}
                    >
                      <Icon aria-hidden className="size-5" strokeWidth={isActive ? 2.25 : 1.75} />
                    </span>
                    <span className={clsx(isActive && 'text-foreground')}>{label}</span>
                  </>
                )}
              </Link>
            </li>
          ))}
        </ul>
      </nav>
    </div>
  )
}

/** Title row at the top of a tab. */
export function PageHeader({
  action,
  subtitle,
  title,
}: {
  action?: React.ReactNode
  subtitle?: string
  title: string
}) {
  return (
    <header className="flex items-end justify-between gap-4 px-6 pt-6 pb-4">
      <div className="min-w-0">
        <h1 className="text-[1.75rem] leading-tight font-semibold tracking-[-0.03em]">{title}</h1>
        {subtitle ? <p className="text-muted-foreground mt-1 text-sm">{subtitle}</p> : null}
      </div>
      {action}
    </header>
  )
}
