import { apiFetch, errorMessage } from './api'

/**
 * Downloads a zip from the API with progress (0..1, or null while the size is
 * unknown). The server sends Content-Length, so the bar is real.
 */
export async function downloadZip(
  path: string,
  onProgress: (fraction: null | number) => void,
  signal?: AbortSignal,
): Promise<{ blob: Blob; count: number }> {
  const res = await apiFetch(path, { signal })
  if (!res.ok) throw new Error(await errorMessage(res))
  const total = Number(res.headers.get('Content-Length')) || 0
  const count = Number(res.headers.get('X-Photo-Count')) || 0
  if (!res.body) return { blob: await res.blob(), count }

  const reader = res.body.getReader()
  const chunks: BlobPart[] = []
  let received = 0
  onProgress(total ? 0 : null)
  for (;;) {
    const { done, value } = await reader.read()
    if (done) break
    chunks.push(value)
    received += value.byteLength
    onProgress(total ? Math.min(received / total, 1) : null)
  }
  return { blob: new Blob(chunks, { type: 'application/zip' }), count }
}

const EOCD = 0x06054b50
const ZIP64_LOCATOR = 0x07064b50
const ZIP64_EOCD = 0x06064b50
const CENTRAL = 0x02014b50
const LOCAL = 0x04034b50
const MAX32 = 0xffffffff

async function bytes(file: Blob, start: number, end: number): Promise<DataView> {
  return new DataView(await file.slice(start, end).arrayBuffer())
}

/**
 * Reads one file out of a zip without loading the whole archive: the end
 * record, the central directory, then that entry only. Handles zip64 (a backup
 * of many photos is over 4 GB) and stored or deflated entries.
 */
export async function readZipEntry(file: Blob, name: string): Promise<null | Uint8Array> {
  const tailStart = Math.max(0, file.size - 65_557)
  const tail = await bytes(file, tailStart, file.size)
  let eocd = -1
  for (let i = tail.byteLength - 22; i >= 0; i--) {
    if (tail.getUint32(i, true) === EOCD) {
      eocd = i
      break
    }
  }
  if (eocd < 0) throw new Error('This file is not a zip.')

  let cdSize = tail.getUint32(eocd + 12, true)
  let cdOffset = tail.getUint32(eocd + 16, true)
  if (cdOffset === MAX32 || cdSize === MAX32) {
    const locator = eocd - 20
    if (locator < 0 || tail.getUint32(locator, true) !== ZIP64_LOCATOR) {
      throw new Error('This zip is damaged.')
    }
    const recordAt = Number(tail.getBigUint64(locator + 8, true))
    const record = await bytes(file, recordAt, recordAt + 56)
    if (record.getUint32(0, true) !== ZIP64_EOCD) throw new Error('This zip is damaged.')
    cdSize = Number(record.getBigUint64(40, true))
    cdOffset = Number(record.getBigUint64(48, true))
  }

  const cd = await bytes(file, cdOffset, cdOffset + cdSize)
  const decoder = new TextDecoder()
  for (let p = 0; p + 46 <= cd.byteLength && cd.getUint32(p, true) === CENTRAL;) {
    const method = cd.getUint16(p + 10, true)
    let compressed = cd.getUint32(p + 20, true)
    let uncompressed = cd.getUint32(p + 24, true)
    const nameLen = cd.getUint16(p + 28, true)
    const extraLen = cd.getUint16(p + 30, true)
    const commentLen = cd.getUint16(p + 32, true)
    let localOffset = cd.getUint32(p + 42, true)
    const entryName = decoder.decode(new Uint8Array(cd.buffer, cd.byteOffset + p + 46, nameLen))

    if (entryName === name) {
      // zip64 extra field: the 0xFFFFFFFF values, in this order.
      let e = p + 46 + nameLen
      const end = e + extraLen
      while (e + 4 <= end) {
        const id = cd.getUint16(e, true)
        const size = cd.getUint16(e + 2, true)
        if (id === 0x0001) {
          let f = e + 4
          if (uncompressed === MAX32) ((uncompressed = Number(cd.getBigUint64(f, true))), (f += 8))
          if (compressed === MAX32) ((compressed = Number(cd.getBigUint64(f, true))), (f += 8))
          if (localOffset === MAX32) localOffset = Number(cd.getBigUint64(f, true))
        }
        e += 4 + size
      }
      const local = await bytes(file, localOffset, localOffset + 30)
      if (local.getUint32(0, true) !== LOCAL) throw new Error('This zip is damaged.')
      const dataStart = localOffset + 30 + local.getUint16(26, true) + local.getUint16(28, true)
      const data = file.slice(dataStart, dataStart + compressed)
      if (method === 0) return new Uint8Array(await data.arrayBuffer())
      if (method === 8) {
        const stream = data.stream().pipeThrough(new DecompressionStream('deflate-raw'))
        return new Uint8Array(await new Response(stream).arrayBuffer())
      }
      throw new Error('This zip uses a compression the app cannot read.')
    }
    p += 46 + nameLen + extraLen + commentLen
  }
  return null
}
