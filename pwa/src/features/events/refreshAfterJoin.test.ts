import { QueryClient } from '@tanstack/react-query'
import { describe, expect, it } from 'vitest'

import { approvalKeys } from '../approvals/api'
import { notificationKeys } from '../notifications/api'
import { photoKeys } from '../photos/api'
import { eventKeys } from './api'
import { refreshAfterJoin } from './refreshAfterJoin'

describe('refreshAfterJoin', () => {
  it('marks what joining can change as stale, and nothing else', async () => {
    const client = new QueryClient()
    const keys = [
      eventKeys.mine,
      notificationKeys.all,
      approvalKeys.list('pending'),
      photoKeys.mine,
      photoKeys.event('e1'),
      ['me'],
    ]
    for (const key of keys) client.setQueryData(key, [])

    await refreshAfterJoin(client)

    const stale = (key: readonly unknown[]) => client.getQueryState(key)?.isInvalidated
    expect(stale(eventKeys.mine)).toBe(true)
    expect(stale(notificationKeys.all)).toBe(true)
    expect(stale(approvalKeys.list('pending'))).toBe(true)
    expect(stale(photoKeys.mine)).toBe(true)
    expect(stale(photoKeys.event('e1'))).toBe(true)
    expect(stale(['me'])).toBe(false)
  })
})
