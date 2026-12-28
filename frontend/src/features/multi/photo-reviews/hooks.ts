import { useInfiniteQuery, useMutation, useQueryClient } from '@tanstack/react-query'

import type { PhotoReviewAction, PhotoReviewStatus } from './types'

import { decidePhotoReview, listPhotoReviews } from './api'

const photoReviewsKey = ['multi', 'photo-reviews'] as const

export function usePhotoReviews(status: PhotoReviewStatus) {
  const query = useInfiniteQuery({
    queryKey: [...photoReviewsKey, status],
    queryFn: ({ pageParam }) => listPhotoReviews(status, pageParam),
    initialPageParam: 0,
    getNextPageParam: (last, pages) => {
      const loaded = pages.reduce((sum, page) => sum + page.items.length, 0)
      return last.items.length > 0 && loaded < last.total ? loaded : undefined
    },
  })

  return {
    ...query,
    reviews: query.data?.pages.flatMap((page) => page.items) ?? [],
    total: query.data?.pages[0]?.total ?? 0,
  }
}

export function useDecidePhotoReview() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ reviewId, action }: { reviewId: string; action: PhotoReviewAction }) =>
      decidePhotoReview(reviewId, action),
    // Also after an error: a colleague may have decided it first.
    onSettled: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: photoReviewsKey }),
        queryClient.invalidateQueries({ queryKey: ['multi', 'event-photos'] }),
      ]),
  })
}
