import { queryOptions } from '@tanstack/react-query'

import { apiJson } from '../../lib/api'

/** UserEventResponse (backend/app/schema/response/web/event.py). */
export type MemberEvent = {
  end_date: null | string
  event_date: string
  id: string
  joined_at: string
  /** Main colour of the event logo, e.g. "#E4572E" (issue #143). */
  logo_color?: null | string
  /** Public URL of the event logo (issue #143). */
  logo_url?: null | string
  name: string
  /** event_status enum: draft | scheduled | archived. */
  status: string
}

export const eventKeys = {
  all: ['events'] as const,
  mine: ['events', 'mine'] as const,
}

export const myEventsQuery = () =>
  queryOptions({
    queryFn: () => apiJson<MemberEvent[]>('/user/event/me'),
    queryKey: eventKeys.mine,
  })

export function joinEvent(code: string) {
  return apiJson<{ event_id: string; joined_at: string }>('/user/event/join', {
    body: { event_code: code },
    method: 'POST',
  })
}

/**
 * Event QR codes hold the bare event code (the staff app encodes
 * `event.event_code`). Also accept a link carrying it, like the mobile app's
 * `toEventCode()`: a `code`/`event_code` query parameter, or the last path segment.
 */
export function extractEventCode(raw: string): string {
  const value = raw.trim()
  if (!/^https?:\/\//i.test(value)) return value
  try {
    const url = new URL(value)
    const fromQuery = url.searchParams.get('event_code') ?? url.searchParams.get('code')
    if (fromQuery) return fromQuery.trim()
    const segments = url.pathname.split('/').filter(Boolean)
    return segments.at(-1) ?? value
  } catch {
    return value
  }
}

/** Where an event stands for the member, from its status and dates. */
export type EventPhase = 'archived' | 'live' | 'past' | 'upcoming'

export function eventPhase(event: MemberEvent, now = new Date()): EventPhase {
  if (event.status === 'archived') return 'archived'
  const start = new Date(event.event_date)
  const end = event.end_date ? new Date(event.end_date) : endOfDay(start)
  if (now < start) return 'upcoming'
  if (now <= end) return 'live'
  return 'past'
}

function endOfDay(date: Date): Date {
  const end = new Date(date)
  end.setHours(23, 59, 59, 999)
  return end
}

const PHASE_ORDER: Record<EventPhase, number> = { archived: 3, live: 0, past: 2, upcoming: 1 }

/**
 * Splits the member's events like the mobile home screen (archived apart), and
 * orders the active ones: live first, then the next upcoming, then the most
 * recent past ones.
 */
export function splitEvents(events: MemberEvent[], now = new Date()) {
  const time = (e: MemberEvent) => new Date(e.event_date).getTime()
  const active = events
    .filter((e) => e.status !== 'archived')
    .sort((a, b) => {
      const pa = eventPhase(a, now)
      const pb = eventPhase(b, now)
      if (pa !== pb) return PHASE_ORDER[pa] - PHASE_ORDER[pb]
      return pa === 'upcoming' ? time(a) - time(b) : time(b) - time(a)
    })
  const archived = events.filter((e) => e.status === 'archived').sort((a, b) => time(b) - time(a))
  return { active, archived }
}

const DAY = new Intl.DateTimeFormat('en-US', { day: 'numeric', month: 'short', year: 'numeric' })

export function formatEventDate(event: Pick<MemberEvent, 'end_date' | 'event_date'>): string {
  const start = new Date(event.event_date)
  if (!event.end_date) return DAY.format(start)
  const end = new Date(event.end_date)
  if (start.toDateString() === end.toDateString()) return DAY.format(start)
  return DAY.formatRange(start, end)
}

/** Month and day for the calendar tile of an event card. */
export function dateTile(iso: string): { day: string; month: string } {
  const date = new Date(iso)
  return {
    day: String(date.getDate()),
    month: date.toLocaleString('en-US', { month: 'short' }).toUpperCase(),
  }
}
