import { CircleCheck, CloudUpload, FolderOpen } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

import { Sheet } from '../../components/Sheet'
import { Button, ErrorAlert } from '../../components/ui'
import { saveBlob } from '../../lib/download'
import { backupFileName, downloadBackup, restoreBackup, type RestoreResult } from './api'

type Stage =
  { kind: 'done'; count: number } | { kind: 'idle' } | { kind: 'saving'; progress: null | number }

/**
 * Figma ui / account page, "Backup your pictures": Backup → progress (75%) →
 * Done. The zip goes to the phone's downloads (on iPhone, the share sheet's
 * "Save to Files"). Below, restore from a backup zip.
 */
export function BackupSheet({ onClose }: { onClose: () => void }) {
  const [stage, setStage] = useState<Stage>({ kind: 'idle' })
  const [error, setError] = useState<null | string>(null)
  const [restoring, setRestoring] = useState(false)
  const [restored, setRestored] = useState<null | RestoreResult>(null)
  const abort = useRef<AbortController | null>(null)
  const picker = useRef<HTMLInputElement>(null)

  useEffect(() => () => abort.current?.abort(), [])

  const backup = async () => {
    setError(null)
    abort.current = new AbortController()
    setStage({ kind: 'saving', progress: null })
    try {
      const { blob, count } = await downloadBackup(
        (progress) => setStage({ kind: 'saving', progress }),
        abort.current.signal,
      )
      saveBlob(blob, backupFileName())
      setStage({ kind: 'done', count })
    } catch (e) {
      if ((e as Error).name === 'AbortError') return
      setError((e as Error).message)
      setStage({ kind: 'idle' })
    }
  }

  const restore = async (file: File | undefined) => {
    if (!file) return
    setError(null)
    setRestored(null)
    setRestoring(true)
    try {
      setRestored(await restoreBackup(file))
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setRestoring(false)
    }
  }

  const percent =
    stage.kind === 'saving' && stage.progress !== null ? Math.round(stage.progress * 100) : null

  return (
    <Sheet onClose={onClose} title="Backup">
      <div className="bg-muted rounded-lg px-4 py-6 text-center">
        <span className="bg-background border-border mx-auto flex size-[52px] items-center justify-center rounded-lg border shadow-xs">
          <CloudUpload
            className={
              stage.kind === 'saving'
                ? 'text-primary size-7 animate-bounce'
                : 'text-muted-foreground size-7'
            }
            strokeWidth={1.75}
          />
        </span>
        <h3 className="text-primary mt-5 text-2xl font-bold">Backup your pictures</h3>
        <p className="text-muted-foreground mx-auto mt-2 max-w-xs text-sm">
          Save every photo you’re in as one zip on this device. Keep it: it also brings back your
          favorites and albums.
        </p>
      </div>

      <div className="mt-4">
        {stage.kind === 'done' ? (
          <Button onClick={onClose} size="lg">
            <CircleCheck className="size-4" />
            Done · {stage.count} photo{stage.count === 1 ? '' : 's'} saved
          </Button>
        ) : stage.kind === 'saving' ? (
          <div
            aria-label="Backing up"
            aria-valuenow={percent ?? undefined}
            className="bg-secondary relative h-11 overflow-hidden rounded-lg"
            role="progressbar"
          >
            <div
              className={
                percent === null
                  ? 'bg-primary/80 absolute inset-y-0 w-1/3 animate-[indeterminate_1.2s_ease-in-out_infinite] rounded-lg'
                  : 'bg-primary absolute inset-y-0 left-0 rounded-lg transition-[width] duration-200'
              }
              style={percent === null ? undefined : { width: `${percent}%` }}
            />
            <span className="text-primary-foreground relative flex h-full items-center justify-center text-sm font-medium mix-blend-difference">
              {percent === null ? 'Preparing your zip…' : `${percent}%`}
            </span>
          </div>
        ) : (
          <Button onClick={() => void backup()} size="lg" variant="secondary">
            Backup
          </Button>
        )}
      </div>

      <div className="text-muted-foreground my-5 flex items-center gap-2.5 text-xs font-semibold">
        <span className="bg-border h-px flex-1" />
        Already have a backup?
        <span className="bg-border h-px flex-1" />
      </div>

      <Button
        loading={restoring}
        onClick={() => picker.current?.click()}
        size="lg"
        variant="outline"
      >
        <FolderOpen className="size-4" />
        Restore from a backup
      </Button>
      <input
        accept=".zip,application/zip,.json,application/json"
        className="hidden"
        onChange={(e) => {
          void restore(e.target.files?.[0])
          e.target.value = ''
        }}
        ref={picker}
        type="file"
      />
      {restored ? (
        <p className="text-success mt-3 flex items-start gap-2 text-sm" role="status">
          <CircleCheck className="mt-0.5 size-4 shrink-0" />
          Restored {restored.favorites} favorite{restored.favorites === 1 ? '' : 's'},{' '}
          {restored.albums} new album{restored.albums === 1 ? '' : 's'} ({restored.album_photos}{' '}
          photos)
          {restored.preferences ? ' and your settings' : ''}.
          {restored.skipped_photos
            ? ` ${restored.skipped_photos} photos you can no longer see were skipped.`
            : ''}
        </p>
      ) : null}
      {error ? <ErrorAlert className="mt-3">{error}</ErrorAlert> : null}
    </Sheet>
  )
}
