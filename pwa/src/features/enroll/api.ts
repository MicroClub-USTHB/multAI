import { apiJson } from '../../lib/api'
import { resizeToJpeg } from '../../lib/image'

/** Limits from backend/app/core/constant.py (MIN/MAX_ENROLL_IMAGES, MAX_IMAGE_SIZE). */
export const MIN_PHOTOS = 3
export const MAX_PHOTOS = 5
const MAX_DIM = 1600

/** Shrinks a camera shot so it uploads fast and stays far below the 5 MB cap. */
export function prepareFacePhoto(file: File): Promise<Blob> {
  return resizeToJpeg(file, MAX_DIM, 0.9)
}

export function enrollFace(photos: Blob[]) {
  const form = new FormData()
  photos.forEach((photo, index) => form.append('files', photo, `face-${index + 1}.jpg`))
  return apiJson<{ id: string }>('/user/enroll', { body: form, method: 'POST' })
}
