import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Trash2, UserX } from 'lucide-react'
import { type ReactNode, useCallback, useState } from 'react'

import { Dialog } from '../../components/Dialog'
import { Button, ErrorAlert, FieldLabel, PasswordInput, TextInput } from '../../components/ui'
import { meKey } from '../auth/api'
import { useSession } from '../auth/session'
import { clearThumbnails } from '../photos/thumbnails'
import { DELETE_WORD, deleteAccount, removeFace, validateDeletion } from './api'

/**
 * Asks before removing the member's face. Afterwards the session has no face,
 * so the router takes them back to the enrolment. `onClose` must be stable
 * (useCallback), like for DeleteAccountDialog: the dialog takes the focus
 * again when it changes.
 */
export function RemoveFaceDialog({ onClose }: { onClose: () => void }) {
  const queryClient = useQueryClient()
  const remove = useMutation({
    mutationFn: removeFace,
    onSuccess: async () => {
      // First the profile, which leaves this page; then the photos it showed.
      await queryClient.invalidateQueries({ queryKey: meKey })
      queryClient.removeQueries({ predicate: (query) => query.queryKey[0] !== meKey[0] })
      clearThumbnails()
    },
  })
  const close = useCallback(() => {
    if (!remove.isPending) onClose()
  }, [onClose, remove.isPending])

  return (
    <Dialog
      footer={
        <>
          <Button disabled={remove.isPending} onClick={close} variant="secondary">
            Cancel
          </Button>
          <Button loading={remove.isPending} onClick={() => remove.mutate()} variant="destructive">
            Remove
          </Button>
        </>
      }
      icon={UserX}
      onClose={close}
      title="Remove your face?"
      tone="destructive"
    >
      <Facts>
        <li>We delete your face and stop looking for you in photos.</li>
        <li>You keep your account and your events, but you need a face to open the app again.</li>
        <li>
          Group photos you haven’t answered may be published without you. Refuse the ones you don’t
          want first.
        </li>
      </Facts>
      {remove.isError ? <ErrorAlert className="mt-4">{remove.error.message}</ErrorAlert> : null}
    </Dialog>
  )
}

/** Confirmed with the password, or by typing DELETE for an account without one. */
export function DeleteAccountDialog({ onClose }: { onClose: () => void }) {
  const { forget, me } = useSession()
  const hasPassword = me?.has_password ?? false
  const [value, setValue] = useState('')
  const [problem, setProblem] = useState<null | string>(null)
  const remove = useMutation({
    mutationFn: () => deleteAccount(hasPassword ? value : null),
    onSuccess: forget,
  })
  const close = useCallback(() => {
    if (!remove.isPending) onClose()
  }, [onClose, remove.isPending])

  const submit = () => {
    const found = validateDeletion(value, hasPassword)
    setProblem(found)
    if (!found && !remove.isPending) remove.mutate()
  }
  const field = {
    error: problem,
    id: 'delete-account-confirm',
    onChange: (e: { target: { value: string } }) => setValue(e.target.value),
    value,
  }

  return (
    <Dialog
      footer={
        <>
          <Button disabled={remove.isPending} onClick={close} variant="secondary">
            Cancel
          </Button>
          <Button loading={remove.isPending} onClick={submit} variant="destructive">
            Delete
          </Button>
        </>
      }
      icon={Trash2}
      onClose={close}
      title="Delete your account?"
      tone="destructive"
    >
      <Facts>
        <li>
          Your profile, face, favorites, albums and answers are deleted. This can’t be undone.
        </li>
        <li>
          Event photos stay with the event, even those you’re in. The team still reviews the ones
          you refused.
        </li>
        <li>
          Group photos you haven’t answered may be published without you. Refuse the ones you don’t
          want first.
        </li>
      </Facts>
      <form
        className="mt-4"
        noValidate
        onSubmit={(e) => {
          e.preventDefault()
          submit()
        }}
      >
        <FieldLabel htmlFor={field.id}>
          {hasPassword ? 'Your password' : `Type ${DELETE_WORD} to confirm`}
        </FieldLabel>
        {hasPassword ? (
          <PasswordInput {...field} autoComplete="current-password" />
        ) : (
          <TextInput {...field} autoCapitalize="characters" autoComplete="off" />
        )}
      </form>
      {remove.isError ? <ErrorAlert className="mt-4">{remove.error.message}</ErrorAlert> : null}
    </Dialog>
  )
}

function Facts({ children }: { children: ReactNode }) {
  return <ul className="text-muted-foreground list-disc space-y-1.5 pl-4 text-sm">{children}</ul>
}
