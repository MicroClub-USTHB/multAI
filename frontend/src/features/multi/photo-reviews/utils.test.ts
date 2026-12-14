import { describe, expect, it } from 'vitest'

import type { PhotoReview } from './types'

import { answersSummary, refusedBy } from './utils'

const review = (changes: Partial<PhotoReview>): PhotoReview => ({
  id: 'r',
  photo_id: 'p',
  event_id: 'e',
  event_name: 'Hackathon',
  status: 'pending',
  requested_by_name: 'Lina',
  requested_by_email: 'lina@test.com',
  reviewed_by_email: null,
  reviewed_at: null,
  created_at: '2026-12-14T10:00:00Z',
  people: 4,
  accepted: 2,
  refused: 1,
  ...changes,
})

describe('refusedBy', () => {
  it('names the first member who refused and counts the others', () => {
    expect(refusedBy(review({}))).toBe('Lina refused this photo')
    expect(refusedBy(review({ refused: 2 }))).toBe('Lina and 1 other refused this photo')
    expect(refusedBy(review({ refused: 3 }))).toBe('Lina and 2 others refused this photo')
  })
  it('falls back when the name or the account is gone', () => {
    expect(refusedBy(review({ requested_by_name: null }))).toMatch(/^lina@test.com/)
    expect(refusedBy(review({ requested_by_name: null, requested_by_email: null }))).toMatch(
      /^A former member/,
    )
  })
})

describe('answersSummary', () => {
  it('mentions the members who have not answered', () => {
    expect(answersSummary(review({}))).toBe('2 of 4 accepted, 1 not answered')
    expect(answersSummary(review({ accepted: 3 }))).toBe('3 of 4 accepted')
  })
})
