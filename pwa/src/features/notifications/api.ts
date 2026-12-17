import { queryOptions } from '@tanstack/react-query'

import { apiJson } from '../../lib/api'

export type MemberNotification = {
  created_at: string
  id: string
  payload: Record<string, unknown>
  read_at: null | string
  type: string
}

export const notificationKeys = { all: ['notifications'] as const }

export function notificationsQuery() {
  return queryOptions({
    queryFn: () =>
      apiJson<{ items: MemberNotification[] }>('/user/notifications').then((r) => r.items),
    queryKey: notificationKeys.all,
    // No push in the PWA yet: poll while the app is open, and on focus.
    refetchInterval: 120_000,
  })
}

export function markNotificationsRead(ids: string[]): Promise<unknown> {
  return apiJson('/user/notifications/read', {
    body: { notification_ids: ids },
    method: 'POST',
  })
}

/** Every unread notification, however many: /read takes at most 100 ids. */
export function markAllNotificationsRead(): Promise<unknown> {
  return apiJson('/user/notifications/read-all', { method: 'POST' })
}

export function unreadCount(items: MemberNotification[] | undefined): number {
  return items?.filter((n) => !n.read_at).length ?? 0
}

/**
 * The approval notifications still asking something. The server marks one
 * read as soon as its photo is decided, wherever (approvals page, Accept all,
 * the app), so a read one has nothing left to approve.
 */
export function pendingApprovals(items: MemberNotification[] | undefined): MemberNotification[] {
  return items?.filter((n) => n.type === 'photo_approval' && !n.read_at) ?? []
}

export type NotificationKind = 'approval' | 'event' | 'photo' | 'system'

export type NotificationTarget =
  { photoId?: string; to: '/approvals' } | { to: '/' } | { to: '/gallery' } | null

/**
 * What a notification says and where a tap leads, by type. The texts come from
 * the payload when it has them (title, then body or message), like the app.
 */
export function describeNotification(n: MemberNotification): {
  body: string
  kind: NotificationKind
  target: NotificationTarget
  title: string
} {
  const text = (key: string) => (typeof n.payload[key] === 'string' ? n.payload[key] : '')
  const photoId = text('photo_id') || undefined
  const body = text('body') || text('message')
  const title = text('title')

  switch (n.type) {
    case 'photo_approval':
      return {
        body: body || 'You appear in a new photo. Choose who can see it.',
        kind: 'approval',
        target: { photoId, to: '/approvals' },
        title: title || 'Photo approval',
      }
    case 'face_match':
    case 'photo_distributed':
      return {
        body: body || 'We recognised you in a new photo. It is in your gallery.',
        kind: 'photo',
        target: { to: '/gallery' },
        title: title || "You're in a new photo",
      }
    case 'event_invite':
      return {
        body: body || 'You have been invited to an event.',
        kind: 'event',
        target: { to: '/' },
        title: title || 'Event invite',
      }
    default:
      return { body, kind: 'system', target: null, title: title || 'Notification' }
  }
}

const RELATIVE = new Intl.RelativeTimeFormat('en', { numeric: 'auto', style: 'short' })
const DAY_MONTH = new Intl.DateTimeFormat('en-US', { day: 'numeric', month: 'short' })

/** "Just now", "5 min. ago", "3 hr. ago", "yesterday", "4 days ago", then "Nov 29". */
export function timeAgo(iso: string, now = new Date()): string {
  const seconds = Math.round((now.getTime() - new Date(iso).getTime()) / 1000)
  if (seconds < 60) return 'Just now'
  if (seconds < 3600) return RELATIVE.format(-Math.floor(seconds / 60), 'minute')
  if (seconds < 86_400) return RELATIVE.format(-Math.floor(seconds / 3600), 'hour')
  const days = Math.floor(seconds / 86_400)
  if (days < 7) return RELATIVE.format(-days, 'day')
  return DAY_MONTH.format(new Date(iso))
}
