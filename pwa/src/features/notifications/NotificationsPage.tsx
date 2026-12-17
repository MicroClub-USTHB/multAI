import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from '@tanstack/react-router'
import { clsx } from 'clsx'
import { CalendarDays, CheckCheck, Images, Info, ShieldCheck } from 'lucide-react'
import { useState } from 'react'

import { PageHeader } from '../../components/AppShell'
import { EmptyState } from '../../components/EmptyState'
import { Button, QueryError, SegmentedTabs, Skeleton } from '../../components/ui'
import { approvalKeys, decide } from '../approvals/api'
import { photoKeys } from '../photos/api'
import {
  describeNotification,
  markAllNotificationsRead,
  markNotificationsRead,
  type MemberNotification,
  type NotificationKind,
  notificationKeys,
  notificationsQuery,
  pendingApprovals,
  timeAgo,
  unreadCount,
} from './api'

const ICONS: Record<NotificationKind, typeof Info> = {
  approval: ShieldCheck,
  event: CalendarDays,
  photo: Images,
  system: Info,
}

type Tab = 'all' | 'approvals' | 'unread'

/**
 * Figma ui / notification: back chevron and "Notifications", the Unread /
 * Approvals tabs, then one card per notification (event avatar, title, time,
 * unread dot, text; approval cards carry "View details" and "Approve").
 * The Figma Uploads tab waits on member uploads (issue #147); event logos and
 * names wait on richer notifications (issue #146).
 */
export function NotificationsPage() {
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const notifications = useQuery(notificationsQuery())
  const unread = unreadCount(notifications.data)
  const [tab, setTab] = useState<Tab>('unread')

  // Mark them read on screen right away; the refetch confirms. A polling
  // refetch already on its way would bring the old state back, so cancel it.
  const showRead = async (isRead: (n: MemberNotification) => boolean) => {
    await queryClient.cancelQueries({ queryKey: notificationKeys.all })
    const readAt = new Date().toISOString()
    queryClient.setQueryData<MemberNotification[]>(notificationKeys.all, (items) =>
      items?.map((n) => (!n.read_at && isRead(n) ? { ...n, read_at: readAt } : n)),
    )
  }
  const refresh = () => queryClient.invalidateQueries({ queryKey: notificationKeys.all })

  const markRead = useMutation({
    mutationFn: markNotificationsRead,
    onMutate: (ids: string[]) => showRead((n) => ids.includes(n.id)),
    onSettled: refresh,
  })

  const markAll = useMutation({
    mutationFn: markAllNotificationsRead,
    onMutate: () => showRead(() => true),
    onSettled: refresh,
  })

  // The server marks the photo's approval notification read with the decision.
  const approve = useMutation({
    mutationFn: ({ photoId }: { n: MemberNotification; photoId: string }) => decide(photoId),
    onSuccess: async (_status, { n }) => {
      await showRead((m) => m.id === n.id)
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: approvalKeys.all }),
        queryClient.invalidateQueries({ queryKey: photoKeys.all }),
        refresh(),
      ])
    },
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

  const items = notifications.data ?? []
  const approvals = pendingApprovals(items)
  const shown =
    tab === 'unread' ? items.filter((n) => !n.read_at) : tab === 'approvals' ? approvals : items

  return (
    <>
      <PageHeader
        action={
          unread ? (
            <Button
              className="px-2.5"
              loading={markAll.isPending}
              onClick={() => markAll.mutate()}
              variant="ghost"
            >
              <CheckCheck className="size-4" />
              <span className="hidden sm:inline">Mark all read</span>
            </Button>
          ) : null
        }
        back="/"
        title="Notifications"
      />
      <div className="px-6 pb-6 md:px-8">
        <div className="mb-5 md:max-w-md">
          <SegmentedTabs
            onChange={setTab}
            options={[
              { label: `Unread (${unread})`, value: 'unread' },
              { label: `Approvals (${approvals.length})`, value: 'approvals' },
              { label: `All (${items.length})`, value: 'all' },
            ]}
            value={tab}
          />
        </div>

        {notifications.isPending ? (
          <div className="space-y-2.5">
            {[0, 1, 2].map((i) => (
              <Skeleton className="h-[76px] rounded-lg" key={i} />
            ))}
          </div>
        ) : notifications.isError ? (
          <QueryError
            message={notifications.error.message}
            onRetry={() => void notifications.refetch()}
          />
        ) : shown.length === 0 ? (
          <EmptyState
            title={
              tab === 'unread'
                ? 'You’re all caught up'
                : tab === 'approvals'
                  ? 'No photos waiting for you'
                  : 'No notifications to show here'
            }
          />
        ) : (
          <ul className="stagger space-y-2.5 md:max-w-2xl" key={tab}>
            {shown.map((n) => (
              <li key={n.id}>
                <NotificationCard
                  approving={approve.isPending && approve.variables?.n.id === n.id}
                  notification={n}
                  onApprove={(photoId) => approve.mutate({ n, photoId })}
                  onOpen={() => open(n)}
                />
              </li>
            ))}
          </ul>
        )}
      </div>
    </>
  )
}

function NotificationCard({
  approving,
  notification,
  onApprove,
  onOpen,
}: {
  approving: boolean
  notification: MemberNotification
  onApprove: (photoId: string) => void
  onOpen: () => void
}) {
  const { body, kind, target, title } = describeNotification(notification)
  const Icon = ICONS[kind]
  const unread = !notification.read_at
  const eventName =
    typeof notification.payload.event_name === 'string' ? notification.payload.event_name : null
  const photoId = target && 'photoId' in target ? target.photoId : undefined

  return (
    <article
      className={clsx(
        'bg-card border-border flex gap-2.5 rounded-lg border p-2.5 transition-shadow hover:shadow-sm',
        target && 'cursor-pointer',
      )}
      onClick={target ? onOpen : undefined}
    >
      <span className="bg-foreground text-primary-foreground flex size-[30px] shrink-0 items-center justify-center rounded-full">
        <Icon aria-hidden className="size-4" />
      </span>
      <div className="min-w-0 flex-1">
        <div className="flex items-start justify-between gap-2">
          <h2 className="text-foreground font-sans text-sm leading-5">{title}</h2>
          <span className="text-muted-foreground flex shrink-0 items-center gap-1.5 text-xs leading-5">
            {timeAgo(notification.created_at)}
            {unread ? (
              <span aria-label="Unread" className="bg-primary size-2 rounded-full" />
            ) : null}
          </span>
        </div>
        {body ? (
          <p className="text-muted-foreground mt-0.5 text-xs">
            {eventName ? <span className="text-primary">{eventName}: </span> : null}
            {body}
          </p>
        ) : null}
        {kind === 'approval' ? (
          <div className="mt-2.5 flex justify-end gap-1.5">
            <Button
              size="sm"
              onClick={(e) => {
                e.stopPropagation()
                onOpen()
              }}
            >
              View details
            </Button>
            {/* Read: its photo is decided, nothing left to approve. */}
            {photoId && unread ? (
              <Button
                size="sm"
                loading={approving}
                onClick={(e) => {
                  e.stopPropagation()
                  onApprove(photoId)
                }}
                variant="secondary"
              >
                Approve
              </Button>
            ) : null}
          </div>
        ) : null}
      </div>
    </article>
  )
}
