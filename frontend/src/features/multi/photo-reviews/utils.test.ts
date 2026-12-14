import { describe, expect, it } from 'vitest'

import type { PhotoReview, RemovalRequest } from './types'

import { answersSummary, reasonText, requestedBy } from './utils'

const request = (changes: Partial<RemovalRequest> = {}): RemovalRequest => ({
  name: 'Lina',
  email: 'lina@test.com',
  reason: 'privacy',
  note: null,
  ...changes,
})

const review = (changes: Partial<PhotoReview>): PhotoReview => ({
  id: 'r',
  photo_id: 'p',
  event_id: 'e',
  event_name: 'Hackathon',
  status: 'pending',
  requests: [request()],
  reviewed_by_email: null,
  reviewed_at: null,
  created_at: '2026-12-14T10:00:00Z',
  people: 4,
  accepted: 2,
  refused: 1,
  ...changes,
})

describe('requestedBy', () => {
  it('names the first member and counts the others', () => {
    expect(requestedBy(review({}))).toBe('Lina asked to remove this photo')
    expect(requestedBy(review({ requests: [request(), request()] }))).toMatch(/^Lina and 1 other /)
    expect(requestedBy(review({ requests: [request(), request(), request()] }))).toMatch(
      /^Lina and 2 others /,
    )
  })
  it('falls back when the name or the account is gone', () => {
    expect(requestedBy(review({ requests: [request({ name: null })] }))).toMatch(/^lina@test.com/)
    expect(requestedBy(review({ requests: [] }))).toMatch(/^A former member/)
  })
})

describe('reasonText', () => {
  it('shows the reason, the note, or that there is none', () => {
    expect(reasonText(request())).toBe('Privacy')
    expect(reasonText(request({ reason: 'other', note: 'My badge' }))).toBe('Other: My badge')
    expect(reasonText(request({ reason: null }))).toBe('No reason given')
  })
})

describe('answersSummary', () => {
  it('mentions the members who have not answered', () => {
    expect(answersSummary(review({}))).toBe('2 of 4 accepted the photo, 1 not answered')
    expect(answersSummary(review({ accepted: 3 }))).toBe('3 of 4 accepted the photo')
  })
})
