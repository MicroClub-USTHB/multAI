import { apiBlob, apiJson } from '../../lib/api'

/** A photo as listed by /user/photos (only approved ones reach members). */
export type Photo = {
  created_at: string
  day_number: null | number
  event_id: string
  face_count: null | number
  id: string
  /** The matching gave it to the member: they can say it is not them. */
  linked_to_me?: boolean
  status: string
  taken_at: null | string
  visibility: string
}

export type EventPhotos = { items: Photo[]; total: number }

/** The API caps a page at 100. */
export const PAGE_SIZE = 60

export const photoKeys = {
  all: ['photos'] as const,
  cover: (eventId: string) => ['photos', 'event', eventId, 'cover'] as const,
  event: (eventId: string) => ['photos', 'event', eventId, 'list'] as const,
  mine: ['photos', 'mine'] as const,
}

/** Photos the member is recognised in (or was approved for), newest first. */
export function listMyPhotos(offset: number): Promise<Photo[]> {
  return apiJson<Photo[]>(`/user/photos?sort=desc&limit=${PAGE_SIZE}&offset=${offset}`)
}

/** An event's public photos plus the member's own, newest first. */
export function listEventPhotos(
  eventId: string,
  offset: number,
  limit = PAGE_SIZE,
): Promise<EventPhotos> {
  return apiJson<EventPhotos>(
    `/user/photos/event/${encodeURIComponent(eventId)}?sort=desc&limit=${limit}&offset=${offset}`,
  )
}

/**
 * Says the member is not on this photo. It leaves their photos (the others on
 * it keep it) and is never given to them again.
 */
export function reportNotMe(photoId: string): Promise<void> {
  return apiJson<unknown>(`/user/photos/${encodeURIComponent(photoId)}/not-me`, {
    method: 'POST',
  }).then(() => undefined)
}

/**
 * Sizes the API serves: `thumb` (480 px) for grids, `medium` (1600 px) for
 * viewing one photo, `original` for download and share. A photo with no
 * smaller copy (one analysed before they existed) comes back as its original.
 */
export type PhotoSize = 'medium' | 'original' | 'thumb'

export function fetchPhotoBlob(
  photoId: string,
  size: PhotoSize,
  signal?: AbortSignal,
): Promise<Blob> {
  return apiBlob(`/user/photos/${encodeURIComponent(photoId)}/image?size=${size}`, signal)
}

/** The server's smaller copies are WebP; uploaded originals never are. */
export function isServerCopy(blob: Blob): boolean {
  return blob.type.split(';')[0].trim().toLowerCase() === 'image/webp'
}

/** Formats every browser can show (an original may be HEIC, which most can't). */
const DISPLAYABLE = new Set(['image/gif', 'image/jpeg', 'image/png', 'image/webp'])

export function canDisplay(mimeType: string): boolean {
  return DISPLAYABLE.has(mimeType.split(';')[0].trim().toLowerCase())
}

/** Figma photo filters: solo is one face, group is more than one, public is visible to everyone. */
export type PhotoKind = 'all' | 'group' | 'public' | 'solo'

export function isKind(photo: Photo, kind: PhotoKind): boolean {
  const faces = photo.face_count ?? 0
  if (kind === 'solo') return faces === 1
  if (kind === 'group') return faces > 1
  if (kind === 'public') return photo.visibility === 'public'
  return true
}

export function countKinds(photos: Photo[]): Record<PhotoKind, number> {
  return {
    all: photos.length,
    group: photos.filter((p) => isKind(p, 'group')).length,
    public: photos.filter((p) => isKind(p, 'public')).length,
    solo: photos.filter((p) => isKind(p, 'solo')).length,
  }
}

const EXTENSIONS: Record<string, string> = {
  'image/heic': 'heic',
  'image/heif': 'heif',
  'image/png': 'png',
  'image/webp': 'webp',
}

/** File name for a download or a share, e.g. multai-2026-12-05-263c2a6c.jpg. */
export function photoFileName(photo: Photo, mimeType: string): string {
  const day = (photo.taken_at ?? photo.created_at).slice(0, 10)
  const ext = EXTENSIONS[mimeType.split(';')[0].trim().toLowerCase()] ?? 'jpg'
  return `multai-${day}-${photo.id.slice(0, 8)}.${ext}`
}
