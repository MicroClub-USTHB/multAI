import { afterEach, describe, expect, it, vi } from 'vitest'

import { setAccessToken } from '../../lib/api'
import {
  describeNotification,
  markAllNotificationsRead,
  type MemberNotification,
  pendingApprovals,
  timeAgo,
  unreadCount,
} from './api'

const note = (over: Partial<MemberNotification>): MemberNotification => ({
  created_at: '2026-12-05T10:00:00Z',
  id: 'n',
  payload: {},
  read_at: null,
  type: 'system',
  ...over,
})

describe('describeNotification', () => {
  it('sends photo approvals to the approval of that photo', () => {
    const d = describeNotification(note({ payload: { photo_id: 'p1' }, type: 'photo_approval' }))
    expect(d.target).toEqual({ photoId: 'p1', to: '/approvals' })
    expect(d.title).toBe('Photo approval')
  })

  it('explains face matches, which carry only a photo id', () => {
    const d = describeNotification(note({ payload: { photo_id: 'p1' }, type: 'face_match' }))
    expect(d.title).toBe("You're in a new photo")
    expect(d.target).toEqual({ to: '/gallery' })
  })

  it('prefers the texts of the payload (body, then message)', () => {
    const d = describeNotification(note({ payload: { message: 'Hello', title: 'Welcome' } }))
    expect(d).toMatchObject({ body: 'Hello', target: null, title: 'Welcome' })
    expect(describeNotification(note({ type: 'brand_new' })).title).toBe('Notification')
  })
})

describe('unreadCount', () => {
  it('counts notifications without read_at', () => {
    expect(unreadCount([note({}), note({ read_at: '2026-12-05T11:00:00Z' })])).toBe(1)
    expect(unreadCount(undefined)).toBe(0)
  })
})

describe('pendingApprovals', () => {
  it('keeps only the approvals still unread: a read one has its photo decided', () => {
    const waiting = note({ id: 'w', payload: { photo_id: 'p1' }, type: 'photo_approval' })
    const decided = note({
      id: 'd',
      payload: { photo_id: 'p2' },
      read_at: '2026-12-05T11:00:00Z',
      type: 'photo_approval',
    })
    const other = note({ id: 'o', type: 'face_match' })
    expect(pendingApprovals([waiting, decided, other])).toEqual([waiting])
    expect(pendingApprovals(undefined)).toEqual([])
  })
})

describe('markAllNotificationsRead', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
    setAccessToken(null)
  })

  it('sends no ids, so more than 100 unread are all marked', async () => {
    const fetchMock = vi.fn<typeof fetch>().mockResolvedValue(
      new Response(JSON.stringify({ marked: 150 }), {
        headers: { 'Content-Type': 'application/json' },
      }),
    )
    vi.stubGlobal('fetch', fetchMock)
    setAccessToken('tok')

    await markAllNotificationsRead()

    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/user/notifications/read-all')
    expect(init?.method).toBe('POST')
    expect(init?.body).toBeUndefined()
  })
})

describe('timeAgo', () => {
  const now = new Date('2026-12-05T12:00:00Z')
  it('reads like a feed', () => {
    expect(timeAgo('2026-12-05T11:59:30Z', now)).toBe('Just now')
    expect(timeAgo('2026-12-05T11:55:00Z', now)).toBe('5 min. ago')
    expect(timeAgo('2026-12-05T09:00:00Z', now)).toBe('3 hr. ago')
    expect(timeAgo('2026-12-04T09:00:00Z', now)).toBe('yesterday')
    expect(timeAgo('2026-11-20T09:00:00Z', now)).toBe('Nov 20')
  })
})
