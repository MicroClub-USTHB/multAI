import { useInfiniteQuery, useMutation, useQueryClient } from '@tanstack/react-query'

import type { PhotoFailureAction } from './types'

import { decidePhotoFailure, listPhotoFailures } from './api'

const photoFailuresKey = ['multi', 'photo-failures'] as const

export function usePhotoFailures(enabled = true) {
  const query = useInfiniteQuery({
    queryKey: photoFailuresKey,
    queryFn: ({ pageParam }) => listPhotoFailures(pageParam),
    initialPageParam: 0,
    enabled,
    getNextPageParam: (last, pages) => {
      const loaded = pages.reduce((sum, page) => sum + page.items.length, 0)
      return last.items.length > 0 && loaded < last.total ? loaded : undefined
    },
  })

  return {
    ...query,
    failures: query.data?.pages.flatMap((page) => page.items) ?? [],
    total: query.data?.pages[0]?.total ?? 0,
  }
}

export function useDecidePhotoFailure() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ failureId, action }: { failureId: string; action: PhotoFailureAction }) =>
      decidePhotoFailure(failureId, action),
    // Also after an error: a colleague may have handled it first.
    onSettled: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: photoFailuresKey }),
        queryClient.invalidateQueries({ queryKey: ['multi', 'event-photos'] }),
      ]),
  })
}
