import { describe, expect, it } from 'vitest'

import { type Approval, decisionMessage, focusFirst } from './api'

const approval = (photo_id: string): Approval => ({
  decided_at: null,
  decision: 'pending',
  id: photo_id,
  photo_id,
})

describe('decisionMessage', () => {
  it('says what happens to the photo', () => {
    expect(decisionMessage('rejected', 'in_review')).toMatch(/hidden while the team reviews/)
    expect(decisionMessage('approved', 'in_review')).toMatch(/team will decide/)
    expect(decisionMessage('approved', 'approved')).toMatch(/gallery/)
    expect(decisionMessage('approved', 'pending')).toMatch(/everyone/)
  })
  it('says the others keep a photo that is not the member', () => {
    expect(decisionMessage('rejected', 'not_me')).toMatch(/others in it keep it/)
  })
})

describe('focusFirst', () => {
  const list = ['a', 'b', 'c'].map(approval)
  it('moves the photo from the notification to the top', () => {
    expect(focusFirst(list, 'c').map((a) => a.photo_id)).toEqual(['c', 'a', 'b'])
  })
  it('keeps the order otherwise', () => {
    expect(focusFirst(list, undefined)).toBe(list)
    expect(focusFirst(list, 'zzz')).toBe(list)
  })
})
