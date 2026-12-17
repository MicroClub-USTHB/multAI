import { afterEach, describe, expect, it, vi } from 'vitest'

import { setAccessToken } from '../../lib/api'
import { acceptAllMessage, type Approval, decideAll, decisionMessage, focusFirst } from './api'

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

describe('decideAll', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
    setAccessToken(null)
  })

  it('accepts only the photos it is given', async () => {
    const fetchMock = vi.fn<typeof fetch>().mockResolvedValue(
      new Response(JSON.stringify({ results: { a: 'approved', b: 'pending' } }), {
        headers: { 'Content-Type': 'application/json' },
      }),
    )
    vi.stubGlobal('fetch', fetchMock)
    setAccessToken('tok')

    const results = await decideAll(['a', 'b'])

    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/user/photos/approvals/decision')
    expect(init?.method).toBe('POST')
    // Never without photo_ids: that would accept photos the member hasn't seen.
    expect(JSON.parse(init?.body as string)).toEqual({
      decision: 'approved',
      photo_ids: ['a', 'b'],
    })
    expect(results).toEqual({ a: 'approved', b: 'pending' })
  })
})

describe('acceptAllMessage', () => {
  it('counts what went public and what still waits', () => {
    expect(acceptAllMessage({ a: 'approved', b: 'pending', c: 'pending' })).toBe(
      '3 photos accepted. 1 is now in your gallery. 2 wait for the others in them.',
    )
  })

  it('mentions the photos the team will decide on', () => {
    expect(acceptAllMessage({ a: 'in_review' })).toBe(
      '1 photo accepted. 1 is with the team, as someone asked to remove it.',
    )
  })

  it('leaves out the photos that no longer waited for the member', () => {
    expect(acceptAllMessage({ a: 'approved', b: 'skipped' })).toBe(
      '1 photo accepted. 1 is now in your gallery.',
    )
    expect(acceptAllMessage({ a: 'skipped' })).toBe('These photos were already decided.')
  })
})
