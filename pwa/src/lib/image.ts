/**
 * Image helpers that keep memory low on phones (iOS Safari kills tabs that hold
 * too many decoded full-size photos).
 */

async function decode(
  blob: Blob,
): Promise<{ height: number; source: CanvasImageSource; width: number; release: () => void }> {
  if (typeof createImageBitmap === 'function') {
    const bitmap = await createImageBitmap(blob)
    return {
      height: bitmap.height,
      source: bitmap,
      width: bitmap.width,
      release: () => bitmap.close(),
    }
  }
  const url = URL.createObjectURL(blob)
  try {
    const img = new Image()
    img.src = url
    await img.decode()
    return { height: img.naturalHeight, source: img, width: img.naturalWidth, release: () => {} }
  } finally {
    URL.revokeObjectURL(url)
  }
}

export function fitWithin(
  width: number,
  height: number,
  maxDim: number,
): { height: number; width: number } {
  const scale = Math.min(1, maxDim / Math.max(width, height))
  return {
    height: Math.max(1, Math.round(height * scale)),
    width: Math.max(1, Math.round(width * scale)),
  }
}

/** Re-encodes an image as JPEG, no larger than maxDim on its longest side. */
export async function resizeToJpeg(blob: Blob, maxDim: number, quality = 0.85): Promise<Blob> {
  const image = await decode(blob)
  try {
    const { height, width } = fitWithin(image.width, image.height, maxDim)
    const canvas = document.createElement('canvas')
    canvas.width = width
    canvas.height = height
    const ctx = canvas.getContext('2d')
    if (!ctx) throw new Error('Canvas 2D indisponible')
    ctx.drawImage(image.source, 0, 0, width, height)
    return await new Promise<Blob>((resolve, reject) =>
      canvas.toBlob(
        (out) => (out ? resolve(out) : reject(new Error('Encodage JPEG impossible'))),
        'image/jpeg',
        quality,
      ),
    )
  } finally {
    image.release()
  }
}

/** Runs at most `limit` jobs at once; the others wait their turn, in order. */
export function createLimiter(limit: number) {
  let active = 0
  const queue: Array<() => void> = []
  const next = () => {
    if (active >= limit) return
    const run = queue.shift()
    if (run) run()
  }
  return function schedule<T>(job: () => Promise<T>): Promise<T> {
    return new Promise<T>((resolve, reject) => {
      queue.push(() => {
        active++
        job()
          .then(resolve, reject)
          .finally(() => {
            active--
            next()
          })
      })
      next()
    })
  }
}
