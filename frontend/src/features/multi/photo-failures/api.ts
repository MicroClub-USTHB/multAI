import { api } from '@/shared/api/client'

import type { PhotoFailureAction, PhotoFailuresPage } from './types'

export const PHOTO_FAILURES_PAGE_SIZE = 24

export function listPhotoFailures(offset: number) {
  return api.get<PhotoFailuresPage>('/staff/photo-failures', {
    limit: PHOTO_FAILURES_PAGE_SIZE,
    offset,
  })
}

export function decidePhotoFailure(failureId: string, action: PhotoFailureAction) {
  return api.post<{ id: string }>(`/staff/photo-failures/${failureId}/${action}`)
}
