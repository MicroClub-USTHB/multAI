import { env } from '@/env'
import { api } from '@/shared/api/client'

import type { EventPhotosPage } from './types'

export const EVENT_PHOTOS_PAGE_SIZE = 24

export function listEventPhotos(eventId: string, offset: number) {
  return api.get<EventPhotosPage>(`/staff/events/${eventId}/photos`, {
    limit: EVENT_PHOTOS_PAGE_SIZE,
    offset,
  })
}

/**
 * Same-origin URL, so the staff cookie authorises the <img> request. `thumb`
 * (480 px) fits a grid tile; a photo with no smaller copy comes back as its
 * original.
 */
export function eventPhotoImageUrl(
  eventId: string,
  photoId: string,
  size: 'medium' | 'original' | 'thumb' = 'original',
) {
  const base = env.VITE_API_BASE_URL.replace(/\/+$/, '')
  return `${base}/staff/events/${eventId}/photos/${photoId}/image?size=${size}`
}
