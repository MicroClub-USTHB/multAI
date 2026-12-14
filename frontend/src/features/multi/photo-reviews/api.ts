import { api } from '@/shared/api/client'

import type { PhotoReviewAction, PhotoReviewsPage, PhotoReviewStatus } from './types'

export const PHOTO_REVIEWS_PAGE_SIZE = 24

export function listPhotoReviews(status: PhotoReviewStatus, offset: number) {
  return api.get<PhotoReviewsPage>('/staff/photo-reviews', {
    status,
    limit: PHOTO_REVIEWS_PAGE_SIZE,
    offset,
  })
}

export function decidePhotoReview(reviewId: string, action: PhotoReviewAction) {
  return api.post<{ id: string }>(`/staff/photo-reviews/${reviewId}/${action}`)
}
