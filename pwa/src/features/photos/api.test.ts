import { describe, expect, it } from 'vitest'

import { canDisplay, countKinds, isKind, isServerCopy, type Photo, photoFileName } from './api'

const photo = (over: Partial<Photo>): Photo => ({
  created_at: '2026-12-05T17:28:04+00:00',
  day_number: 1,
  event_id: 'e',
  face_count: 1,
  id: '263c2a6c-6905-4567-9829-3b7c400f3731',
  status: 'approved',
  taken_at: null,
  visibility: 'private',
  ...over,
})

describe('photo kinds', () => {
  it('splits solo (one face) and group (more than one), like the mobile gallery', () => {
    expect(isKind(photo({ face_count: 1 }), 'solo')).toBe(true)
    expect(isKind(photo({ face_count: 3 }), 'group')).toBe(true)
    expect(isKind(photo({ face_count: 0 }), 'solo')).toBe(false)
    expect(isKind(photo({ face_count: null }), 'all')).toBe(true)
  })

  it('counts each tab', () => {
    const photos = [1, 1, 2, 5, 0].map((n) => photo({ face_count: n }))
    expect(countKinds(photos)).toEqual({ all: 5, group: 2, public: 0, solo: 2 })
  })

  it('keeps public photos under Public', () => {
    expect(isKind(photo({ visibility: 'public' }), 'public')).toBe(true)
    expect(isKind(photo({ visibility: 'private' }), 'public')).toBe(false)
  })
})

describe('photoFileName', () => {
  it('uses the day the photo was taken and its type', () => {
    expect(photoFileName(photo({ taken_at: '2026-11-15T09:00:00+00:00' }), 'image/png')).toBe(
      'multai-2026-11-15-263c2a6c.png',
    )
  })

  it('falls back to the upload day and .jpg', () => {
    expect(photoFileName(photo({}), 'image/jpeg; charset=binary')).toBe(
      'multai-2026-12-05-263c2a6c.jpg',
    )
    expect(photoFileName(photo({}), '')).toBe('multai-2026-12-05-263c2a6c.jpg')
  })
})

describe('photo sizes', () => {
  it('tells the server copies (WebP) from an original sent as a fallback', () => {
    expect(isServerCopy(new Blob([], { type: 'image/webp' }))).toBe(true)
    expect(isServerCopy(new Blob([], { type: 'image/jpeg' }))).toBe(false)
    expect(isServerCopy(new Blob([], { type: 'image/heic' }))).toBe(false)
  })

  it('only shows formats every browser can display', () => {
    expect(canDisplay('image/jpeg')).toBe(true)
    expect(canDisplay('image/webp')).toBe(true)
    expect(canDisplay('IMAGE/PNG; charset=binary')).toBe(true)
    expect(canDisplay('image/heic')).toBe(false)
  })
})
