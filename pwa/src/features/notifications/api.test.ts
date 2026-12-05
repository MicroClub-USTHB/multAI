import { describe, expect, it } from 'vitest'

import { describeNotification, type MemberNotification, timeAgo, unreadCount } from './api'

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
