import { useQuery } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { Bell } from 'lucide-react'

import { notificationsQuery, unreadCount } from './api'

/** Bell of the home header with the unread count (events_screen.dart). */
export function NotificationBell() {
  const notifications = useQuery(notificationsQuery())
  const unread = unreadCount(notifications.data)
  return (
    <Link
      aria-label={unread ? `Notifications, ${unread} unread` : 'Notifications'}
      className="bg-background border-ring text-foreground hover:bg-muted relative flex size-11 items-center justify-center rounded-full border transition-colors"
      to="/notifications"
    >
      <Bell className="size-6" strokeWidth={1.75} />
      {unread ? (
        <span className="bg-destructive ring-background absolute -top-1 -right-1 flex h-[18px] min-w-[18px] items-center justify-center rounded-full px-1 text-[10px] font-semibold text-white tabular-nums ring-2">
          {unread > 9 ? '9+' : unread}
        </span>
      ) : null}
    </Link>
  )
}
