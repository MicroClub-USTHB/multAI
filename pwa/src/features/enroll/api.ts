import { apiJson } from '../../lib/api'
import { resizeToJpeg } from '../../lib/image'

/** The angles asked for, in order (same set as the mobile app). */
export const PHOTO_TYPES = [
  {
    instruction: 'Face the camera directly',
    key: 'frontal',
    label: 'Front view',
    required: true,
    tips: ['Look straight at the camera', 'Keep a neutral expression'],
  },
  {
    instruction: 'Turn head slightly left',
    key: 'leftProfile',
    label: 'Turn left',
    required: true,
    tips: ['Turn head ~30° to the left', 'Keep both eyes visible'],
  },
  {
    instruction: 'Turn head slightly right',
    key: 'rightProfile',
    label: 'Turn right',
    required: true,
    tips: ['Turn head ~30° to the right', 'Keep both eyes visible'],
  },
  {
    instruction: 'Tilt head slightly up',
    key: 'extra1',
    label: 'Tilt up',
    required: false,
    tips: ['Tilt chin slightly upward', 'Keep face relaxed'],
  },
  {
    instruction: 'Tilt head slightly down',
    key: 'extra2',
    label: 'Tilt down',
    required: false,
    tips: ['Tilt chin slightly downward', 'Keep face relaxed'],
  },
] as const

export type PhotoType = (typeof PHOTO_TYPES)[number]['key']

export const REQUIRED_COUNT = PHOTO_TYPES.filter((t) => t.required).length

// 800 px on the long edge: the backend detector runs at 640x640 and the
// recogniser crops 112 px faces, so 1600 only added upload bytes.
const MAX_DIM = 800
/** MAX_IMAGE_SIZE in backend/app/core/constant.py (and PhotoProcessor's 5 MB cap). */
const MAX_BYTES = 5 * 1024 * 1024
const ALLOWED = ['image/jpeg', 'image/png', 'image/heic', 'image/heif', 'image/webp']

/** PhotoProcessor.processAndValidate: type check, then shrink to a JPEG under 5 MB. */
export async function preparePhoto(blob: Blob): Promise<Blob> {
  if (blob.type && !ALLOWED.includes(blob.type)) {
    throw new Error('Invalid format. Use JPG, PNG, HEIC, or WEBP.')
  }
  let out: Blob
  try {
    out = await resizeToJpeg(blob, MAX_DIM, 0.85)
  } catch {
    throw new Error('Failed to process photo')
  }
  if (out.size > MAX_BYTES) throw new Error('Photo exceeds 5MB limit after compression.')
  return out
}

/** First enrolment, or with retake a new face that replaces the current one. */
export function enrollFace(photos: Blob[], { retake = false }: { retake?: boolean } = {}) {
  const form = new FormData()
  photos.forEach((photo, index) => form.append('files', photo, `face-${index + 1}.jpg`))
  return apiJson<{ id: string }>(retake ? '/user/enroll/retake' : '/user/enroll', {
    body: form,
    method: 'POST',
  })
}
