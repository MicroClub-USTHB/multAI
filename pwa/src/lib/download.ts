import { fetchPhotoBlob, type Photo, photoFileName } from '../features/photos/api'

/** iPhone/iPad, including iPadOS that reports itself as a Mac. */
export const IS_IOS =
  typeof navigator !== 'undefined' &&
  (/iPad|iPhone|iPod/.test(navigator.userAgent) ||
    (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1))

/** Saves a blob as a file. `<a download>` is ignored by iOS, so it opens there instead. */
export function saveBlob(blob: Blob, fileName: string) {
  const url = URL.createObjectURL(blob)
  if (IS_IOS) {
    window.open(url, '_blank') ?? (window.location.href = url)
  } else {
    const link = document.createElement('a')
    link.href = url
    link.download = fileName
    link.rel = 'noopener'
    link.style.display = 'none'
    document.body.append(link)
    link.click()
    link.remove()
  }
  // Give the browser time to start reading the file before it is released.
  setTimeout(() => URL.revokeObjectURL(url), 60_000)
}

/**
 * Saves one photo from a grid ("…" menu): the original, through the share
 * sheet on iPhone (how photos reach the Photos app), a download elsewhere.
 * Returns false when the user closed the share sheet.
 */
export async function savePhoto(photo: Photo): Promise<boolean> {
  const blob = await fetchPhotoBlob(photo.id, 'original')
  const name = photoFileName(photo, blob.type)
  const file = new File([blob], name, { type: blob.type })
  if (IS_IOS && navigator.canShare?.({ files: [file] })) {
    try {
      await navigator.share({ files: [file] })
      return true
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') return false
    }
  }
  saveBlob(blob, name)
  return true
}

/** Shares one photo as a file where the browser can, else throws. */
export async function sharePhoto(photo: Photo): Promise<void> {
  const blob = await fetchPhotoBlob(photo.id, 'original')
  const file = new File([blob], photoFileName(photo, blob.type), { type: blob.type })
  if (!navigator.canShare?.({ files: [file] })) throw new Error('Sharing is not available here.')
  await navigator.share({ files: [file] })
}
