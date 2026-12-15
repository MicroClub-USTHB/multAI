import { useInfiniteQuery } from '@tanstack/react-query'
import { useState } from 'react'

import type { Photo } from './api'

import { readPhotosSeenAt } from '../../lib/prefs'
import { myPhotosQuery } from './queries'

/** The newest arrival time among the photos, as the server wrote it. */
export const newestOf = (photos: Photo[]) =>
  photos.reduce<null | string>((max, p) => (!max || p.created_at > max ? p.created_at : max), null)

/**
 * Photos of the member that arrived since they last opened the gallery. The
 * first time ever, nothing counts as new: there is nothing to compare with,
 * and every photo being "new" would mean nothing.
 */
export function useNewPhotos() {
  const query = useInfiniteQuery(myPhotosQuery())
  const photos = query.data?.pages.flat() ?? []
  // Read once, so the badges stay put while the member looks at them.
  const [seenAt] = useState(readPhotosSeenAt)
  const fresh = seenAt ? photos.filter((p) => p.created_at > seenAt) : []
  return {
    fresh,
    isNew: (photo: Photo) => Boolean(seenAt && photo.created_at > seenAt),
    /** Arrival time of the newest photo loaded, to mark as seen. */
    newest: newestOf(photos),
    photos,
    ready: query.isSuccess,
    seenAt,
  }
}
