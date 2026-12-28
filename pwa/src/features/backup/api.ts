import { apiJson } from '../../lib/api'
import { downloadZip, readZipEntry } from '../../lib/zip'

/** Every photo the member can see in one event, as one zip. */
export function downloadEventZip(
  eventId: string,
  onProgress: (f: null | number) => void,
  signal?: AbortSignal,
) {
  return downloadZip(
    `/user/photos/event/${encodeURIComponent(eventId)}/download`,
    onProgress,
    signal,
  )
}

/** All the member's photos by event, plus backup.json to restore later. */
export function downloadBackup(onProgress: (f: null | number) => void, signal?: AbortSignal) {
  return downloadZip('/user/backup', onProgress, signal)
}

export type RestoreResult = {
  album_photos: number
  albums: number
  favorites: number
  preferences: boolean
  skipped_photos: number
}

/**
 * Restores from a backup zip (or its backup.json). Only backup.json is read,
 * on the phone; the photos stay on the server, so nothing big is uploaded.
 */
export async function restoreBackup(file: File): Promise<RestoreResult> {
  let raw: string
  if (file.name.toLowerCase().endsWith('.json')) {
    raw = await file.text()
  } else {
    const bytes = await readZipEntry(file, 'backup.json')
    if (!bytes) throw new Error('No backup.json in this zip. Pick a MultiAI backup.')
    raw = new TextDecoder().decode(bytes)
  }
  let manifest: unknown
  try {
    manifest = JSON.parse(raw)
  } catch {
    throw new Error('The backup file is damaged.')
  }
  return apiJson<RestoreResult>('/user/backup/restore', {
    body: manifest as object,
    method: 'POST',
  })
}

/** multai-backup-2026-12-09.zip */
export function backupFileName(now = new Date()): string {
  return `MultiAI-backup-${now.toISOString().slice(0, 10)}.zip`
}
