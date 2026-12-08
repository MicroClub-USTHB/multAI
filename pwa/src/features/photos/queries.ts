import { infiniteQueryOptions, queryOptions } from '@tanstack/react-query'

import { listEventPhotos, listMyPhotos, PAGE_SIZE, photoKeys } from './api'

export function myPhotosQuery() {
  return infiniteQueryOptions({
    queryFn: ({ pageParam }) => listMyPhotos(pageParam),
    queryKey: photoKeys.mine,
    initialPageParam: 0,
    getNextPageParam: (lastPage, pages) =>
      lastPage.length < PAGE_SIZE ? undefined : pages.length * PAGE_SIZE,
  })
}

export function eventPhotosQuery(eventId: string) {
  return infiniteQueryOptions({
    queryFn: ({ pageParam }) => listEventPhotos(eventId, pageParam),
    queryKey: photoKeys.event(eventId),
    initialPageParam: 0,
    getNextPageParam: (lastPage, pages) => {
      const loaded = pages.reduce((n, page) => n + page.items.length, 0)
      return loaded < lastPage.total && lastPage.items.length > 0 ? loaded : undefined
    },
  })
}

/**
 * Two newest photos and the photo count of an event: the folder card shows two
 * photos, the event page uses the first as its cover.
 */
export function eventCoverQuery(eventId: string) {
  return queryOptions({
    queryFn: () => listEventPhotos(eventId, 0, 2),
    queryKey: photoKeys.cover(eventId),
    select: (page) => ({
      photoId: page.items[0]?.id ?? null,
      photoIds: page.items.map((p) => p.id),
      total: page.total,
    }),
    staleTime: 5 * 60_000,
  })
}
