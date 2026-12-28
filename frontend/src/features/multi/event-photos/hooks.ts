import {
  useInfiniteQuery,
  useMutation,
  useQueryClient,
} from '@tanstack/react-query'

import {
  EVENT_PHOTOS_PAGE_SIZE,
  listEventPhotos,
  reviewLowConfidencePhoto,
  type LowConfidenceReviewDecision,
} from './api'

export const eventPhotosKey = (eventId: string, needsLook = false) =>
  ['multi', 'event-photos', eventId, { needsLook }] as const

export function useEventPhotos(eventId: string, needsLook = false) {
  const query = useInfiniteQuery({
    queryKey: eventPhotosKey(eventId, needsLook),
    queryFn: ({ pageParam }) => listEventPhotos(eventId, pageParam, needsLook),
    initialPageParam: 0,
    getNextPageParam: (last, pages) => {
      const loaded = pages.length * EVENT_PHOTOS_PAGE_SIZE
      return loaded < last.total ? loaded : undefined
    },
  })

  return {
    ...query,
    photos: query.data?.pages.flatMap((page) => page.items) ?? [],
    total: query.data?.pages[0]?.total ?? 0,
    needsLookTotal: query.data?.pages[0]?.needs_look_total ?? 0,
  }
}

export function useReviewLowConfidencePhoto(eventId: string) {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({
      photoId,
      decision,
    }: {
      photoId: string
      decision: LowConfidenceReviewDecision
    }) => reviewLowConfidencePhoto(eventId, photoId, decision),
    // Also after an error: the photo may have left the review meanwhile.
    onSettled: () =>
      queryClient.invalidateQueries({
        queryKey: ['multi', 'event-photos', eventId],
      }),
  })
}
