import { useState } from 'react'

import { Dialog } from '../../components/Dialog'
import { Button, ErrorAlert } from '../../components/ui'
import { NOTE_MAX_LENGTH, REMOVAL_REASONS, type Removal, type RemovalReason } from './api'

/** Asks why the member wants the photo removed, so the team can decide. */
export function RemovalDialog({
  busy,
  error,
  onClose,
  onSubmit,
}: {
  busy: boolean
  error: null | string
  onClose: () => void
  onSubmit: (removal: Removal) => void
}) {
  const [reason, setReason] = useState<null | RemovalReason>(null)
  const [note, setNote] = useState('')
  const ready = reason !== null && (reason !== 'other' || note.trim() !== '')
  // Not them: nothing for the team to decide, only this member leaves the photo.
  const notMe = reason === 'not_me'

  return (
    <Dialog
      description={
        notMe
          ? "It leaves your photos and won't be shown to you again. The others in it keep it."
          : 'The photo is hidden while the team decides. If they accept, it is deleted for everyone. If not, it is published to the people in it.'
      }
      footer={
        <>
          <Button disabled={busy} onClick={onClose} variant="outline">
            Cancel
          </Button>
          <Button
            disabled={busy || !ready}
            loading={busy}
            onClick={() =>
              reason && onSubmit(reason === 'other' ? { note: note.trim(), reason } : { reason })
            }
            variant="destructive"
          >
            {notMe ? 'Remove from my photos' : 'Send request'}
          </Button>
        </>
      }
      onClose={onClose}
      title={notMe ? 'Remove from your photos' : 'Ask to remove this photo'}
    >
      <fieldset disabled={busy}>
        <legend className="mb-2 text-sm font-medium">Why should it be removed?</legend>
        <div className="space-y-2">
          {REMOVAL_REASONS.map((r) => (
            <label
              className="border-border has-checked:border-primary flex min-h-11 items-center gap-3 rounded-lg border px-3 text-sm"
              key={r.value}
            >
              <input
                checked={reason === r.value}
                className="accent-primary size-4"
                name="removal-reason"
                onChange={() => setReason(r.value)}
                type="radio"
              />
              {r.label}
            </label>
          ))}
        </div>
        {reason === 'other' ? (
          <textarea
            aria-label="Tell the team why"
            className="border-border bg-background mt-2 w-full rounded-lg border px-3 py-2 text-base"
            maxLength={NOTE_MAX_LENGTH}
            onChange={(e) => setNote(e.target.value)}
            placeholder="Tell the team why"
            rows={3}
            value={note}
          />
        ) : null}
      </fieldset>
      {error ? <ErrorAlert className="mt-3">{error}</ErrorAlert> : null}
    </Dialog>
  )
}
