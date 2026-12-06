import { useEffect, useState } from 'react'

import { createLimiter, resizeToJpeg } from '../../lib/image'
import { fetchPhotoBlob, isServerCopy } from './api'

/**
 * Grid thumbnails, kept in a bounded cache. The API serves a 480 px copy of
 * each photo; a photo analysed before those existed comes back as its
 * original (up to several MB), which would blow the memory budget of iOS
 * Safari in a grid, so that one is shrunk here and its bytes dropped.
 */

const THUMB_MAX_DIM = 480
const MAX_CACHED = 300
const schedule = createLimiter(3)

const cache = new Map<string, string>() // photoId -> object URL, oldest first
const pending = new Map<string, Promise<string>>()

function remember(photoId: string, url: string): void {
  cache.set(photoId, url)
  while (cache.size > MAX_CACHED) {
    const [oldestId, oldestUrl] = cache.entries().next().value as [string, string]
    cache.delete(oldestId)
    URL.revokeObjectURL(oldestUrl)
  }
}

/** The cached thumbnail, if any (used as a placeholder by the viewer). */
export function peekThumbnail(photoId: string): null | string {
  return cache.get(photoId) ?? null
}

export function loadThumbnail(photoId: string): Promise<string> {
  const cached = cache.get(photoId)
  if (cached) {
    cache.delete(photoId) // move to the newest end of the LRU order
    cache.set(photoId, cached)
    return Promise.resolve(cached)
  }
  let job = pending.get(photoId)
  if (!job) {
    job = schedule(async () => {
      const fetched = await fetchPhotoBlob(photoId, 'thumb')
      let thumb = fetched
      if (!isServerCopy(fetched)) {
        try {
          thumb = await resizeToJpeg(fetched, THUMB_MAX_DIM, 0.8)
        } catch {
          // not decodable here (e.g. HEIC outside Safari): keep it as is
        }
      }
      const url = URL.createObjectURL(thumb)
      remember(photoId, url)
      return url
    }).finally(() => pending.delete(photoId))
    pending.set(photoId, job)
  }
  return job
}

/** How many thumbnails are kept in memory right now. */
export function cachedThumbnailCount(): number {
  return cache.size
}

/** Drops every thumbnail (on sign-out, so the next member can't see them). */
export function clearThumbnails(): void {
  cache.forEach((url) => URL.revokeObjectURL(url))
  cache.clear()
}

type ThumbnailState = { error: boolean; url: null | string }

/** Loads a thumbnail once `enabled` turns true (the tile is on screen). */
export function useThumbnail(photoId: null | string, enabled: boolean): ThumbnailState {
  const [state, setState] = useState<ThumbnailState & { id: null | string }>(() => ({
    error: false,
    id: photoId,
    url: photoId ? peekThumbnail(photoId) : null,
  }))
  const current =
    state.id === photoId
      ? state
      : { error: false, id: photoId, url: photoId ? peekThumbnail(photoId) : null }
  if (current !== state) setState(current)

  useEffect(() => {
    if (!enabled || !photoId || current.url) return
    let alive = true
    loadThumbnail(photoId).then(
      (url) => alive && setState({ error: false, id: photoId, url }),
      () => alive && setState({ error: true, id: photoId, url: null }),
    )
    return () => {
      alive = false
    }
  }, [current.url, enabled, photoId])

  return { error: current.error, url: current.url }
}
