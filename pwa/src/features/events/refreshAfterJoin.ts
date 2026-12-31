import type { QueryClient } from '@tanstack/react-query'

import { approvalKeys } from '../approvals/api'
import { notificationKeys } from '../notifications/api'
import { photoKeys } from '../photos/api'
import { eventKeys } from './api'

/**
 * Joining an event looks for the member in its photos already analysed, and
 * the server answers once that is done: the photos found, the group photos to
 * approve and their notification already exist. Refetch them with the events,
 * or the bell, the Approvals banner and My photos stay as they were until the
 * next poll or a reload.
 */
export function refreshAfterJoin(queryClient: QueryClient): Promise<unknown> {
  return Promise.all(
    [eventKeys.all, notificationKeys.all, approvalKeys.all, photoKeys.all].map((queryKey) =>
      queryClient.invalidateQueries({ queryKey }),
    ),
  )
}
