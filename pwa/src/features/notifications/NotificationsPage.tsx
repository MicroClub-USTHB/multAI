import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from '@tanstack/react-router'
import { clsx } from 'clsx'
import { CalendarDays, CheckCheck, ChevronRight, Images, Info, ShieldCheck } from 'lucide-react'

import { PageBanner } from '../../components/AppShell'
import { BackButton } from '../../components/BackButton'
import { EmptyState } from '../../components/EmptyState'
import { Button, QueryError, Skeleton } from '../../components/ui'
import {
  describeNotification,
  markNotificationsRead,
  type MemberNotification,
  type NotificationKind,
  notificationKeys,
  notificationsQuery,
  timeAgo,
  unreadCount,
} from './api'

const ICONS: Record<NotificationKind, { className: string; icon: typeof Info }> = {
  approval: { className: 'bg-lavender/15 text-lavender', icon: ShieldCheck },
  event: { className: 'bg-indigo/20 text-ring', icon: CalendarDays },
  photo: { className: 'bg-success/15 text-success', icon: Images },
  system: { className: 'bg-muted text-muted-foreground', icon: Info },
}

/** Notifications (notifications_screen.dart): newest first, tap to open, mark all read. */
export function NotificationsPage() {
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const notifications = useQuery(notificationsQuery())
  const unread = unreadCount(notifications.data)

  const markRead = useMutation({
    mutationFn: markNotificationsRead,
    onMutate: (ids: string[]) => {
      const readAt = new Date().toISOString()
      queryClient.setQueryData<MemberNotification[]>(notificationKeys.all, (items) =>
        items?.map((n) => (ids.includes(n.id) && !n.read_at ? { ...n, read_at: readAt } : n)),
      )
    },
    // Mark them read on screen right away; the refetch confirms.
    onSettled: () => queryClient.invalidateQueries({ queryKey: notificationKeys.all }),
  })

  const open = (n: MemberNotification) => {
    if (!n.read_at) markRead.mutate([n.id])
    const { target } = describeNotification(n)
    if (!target) return
    if (target.to === '/approvals') {
      void navigate({ search: { photoId: target.photoId }, to: '/approvals' })
    } else {
      void navigate({ to: target.to })
    }
  }

  const status = notifications.isSuccess
    ? unread
      ? `${unread} unread`
      : 'You’re all caught up'
    : undefined
  const markAll = () =>
    markRead.mutate(notifications.data?.filter((n) => !n.read_at).map((n) => n.id) ?? [])

  return (
    <div className="px-6 pb-6">
      <div className="md:hidden">
        <BackButton fallback="/" label="Home" />
      </div>
      <header className="mb-5 flex items-end justify-between gap-4 md:hidden">
        <div>
          <h1 className="text-[1.75rem] leading-tight font-semibold tracking-[-0.03em]">
            Notifications
          </h1>
          {status ? <p className="text-muted-foreground mt-1 text-sm">{status}</p> : null}
        </div>
        {unread ? (
          <Button className="px-2.5" onClick={markAll} variant="ghost">
            <CheckCheck className="size-4" />
            Mark all read
          </Button>
        ) : null}
      </header>
      <div className="hidden pt-6 pb-6 md:block">
        <PageBanner
          actions={
            unread ? (
              <Button className="bg-paper text-navy hover:bg-white" onClick={markAll}>
                <CheckCheck className="size-4" />
                Mark all read
              </Button>
            ) : null
          }
          description={status ?? 'Photos you’re in, invitations and news.'}
          title="Notifications"
        />
      </div>

      {notifications.isPending ? (
        <div className="space-y-2.5">
          {[0, 1, 2].map((i) => (
            <Skeleton className="h-[76px] rounded-xl" key={i} />
          ))}
        </div>
      ) : notifications.isError ? (
        <QueryError
          message={notifications.error.message}
          onRetry={() => void notifications.refetch()}
        />
      ) : notifications.data.length === 0 ? (
        <EmptyState title="No notifications yet">
          We&apos;ll let you know when you&apos;re in new photos or a photo needs your OK.
        </EmptyState>
      ) : (
        <ul className="rise-in space-y-2.5 md:max-w-3xl">
          {notifications.data.map((n) => (
            <li key={n.id}>
              <NotificationRow notification={n} onOpen={() => open(n)} />
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

function NotificationRow({
  notification,
  onOpen,
}: {
  notification: MemberNotification
  onOpen: () => void
}) {
  const { body, kind, target, title } = describeNotification(notification)
  const { className, icon: Icon } = ICONS[kind]
  const unread = !notification.read_at

  return (
    <button
      className={clsx(
        'flex w-full items-start gap-3 rounded-xl border p-3.5 text-left transition-colors',
        unread ? 'bg-card border-lavender/25' : 'border-border hover:bg-card active:bg-card',
      )}
      onClick={onOpen}
      type="button"
    >
      <span
        className={clsx(
          'flex size-10 shrink-0 items-center justify-center rounded-full',
          className,
        )}
      >
        <Icon className="size-[18px]" />
      </span>
      <span className="min-w-0 flex-1">
        <span className="flex items-baseline justify-between gap-2">
          <span
            className={clsx(
              'truncate text-sm',
              unread ? 'font-semibold' : 'text-foreground/85 font-medium',
            )}
          >
            {title}
          </span>
          <span className="text-muted-foreground shrink-0 text-[11px]">
            {timeAgo(notification.created_at)}
          </span>
        </span>
        {body ? (
          <span className="text-muted-foreground mt-0.5 line-clamp-2 block text-[13px] leading-snug">
            {body}
          </span>
        ) : null}
        {kind === 'approval' ? (
          <span className="text-lavender mt-1.5 block text-xs font-medium">Review photo</span>
        ) : null}
      </span>
      {unread ? (
        <span aria-label="Unread" className="bg-lavender mt-1.5 size-2 shrink-0 rounded-full" />
      ) : target ? (
        <ChevronRight className="text-muted-foreground mt-2.5 size-4 shrink-0" />
      ) : null}
    </button>
  )
}
