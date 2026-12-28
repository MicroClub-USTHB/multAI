// @vitest-environment node
import { describe, expect, it } from 'vitest'

import { readZipEntry } from './zip'
import { DEFLATED, STORED, ZIP64 } from './zip.fixtures'

const blob = (b64: string) => new Blob([Uint8Array.from(atob(b64), (c) => c.charCodeAt(0))])
const text = (bytes: null | Uint8Array) => (bytes ? new TextDecoder().decode(bytes) : null)

describe('readZipEntry', () => {
  it('reads a stored entry', async () => {
    expect(text(await readZipEntry(blob(STORED), 'backup.json'))).toBe(
      '{"app":"multai","version":1}',
    )
  })

  it('reads a deflated entry', async () => {
    expect(text(await readZipEntry(blob(DEFLATED), 'backup.json'))).toBe(
      '{"app":"multai","version":1}',
    )
  })

  it('reads a zip64 entry, as in backups over 4 GB', async () => {
    expect(text(await readZipEntry(blob(ZIP64), 'backup.json'))).toBe(
      '{"app":"multai","version":1}',
    )
  })

  it('returns null when the entry is missing and throws on a non-zip', async () => {
    expect(await readZipEntry(blob(STORED), 'nope.json')).toBeNull()
    await expect(readZipEntry(new Blob(['hello']), 'backup.json')).rejects.toThrow('not a zip')
  })
})
