import { useMutation, useQueryClient } from '@tanstack/react-query'
import { CircleCheck, ScanLine } from 'lucide-react'
import { type FormEvent, useState } from 'react'

import { Button, ErrorAlert, TextInput } from '../../components/ui'
import { ApiError } from '../../lib/api'
import { eventKeys, extractEventCode, joinEvent, type MemberEvent } from './api'
import { QrScanner } from './QrScanner'

/** Turns the join errors of /user/event/join into member-friendly text. */
function joinErrorMessage(error: Error): string {
  if (error instanceof ApiError && error.status === 404) {
    return "This code doesn't match any event. Check it and try again."
  }
  if (error instanceof ApiError && error.status === 403) {
    return "You've already joined this event."
  }
  return error.message
}

/**
 * "Join an event" (the join section of events_screen.dart): type the code or
 * scan the QR code, which fills the field, then join.
 */
export function JoinEventCard({ onJoined }: { onJoined: (eventId: string) => void }) {
  const queryClient = useQueryClient()
  const [code, setCode] = useState('')
  const [fieldError, setFieldError] = useState<null | string>(null)
  const [scanning, setScanning] = useState(false)
  const [joinedName, setJoinedName] = useState<null | string>(null)

  const mutation = useMutation({
    mutationFn: (eventCode: string) => joinEvent(eventCode),
    onSuccess: async ({ event_id }) => {
      setCode('')
      await queryClient.invalidateQueries({ queryKey: eventKeys.all })
      const events = queryClient.getQueryData<MemberEvent[]>(eventKeys.mine)
      setJoinedName(events?.find((e) => e.id === event_id)?.name ?? 'the event')
      onJoined(event_id)
    },
  })

  const submit = (event: FormEvent) => {
    event.preventDefault()
    const value = extractEventCode(code)
    setJoinedName(null)
    if (!value) {
      setFieldError('Please enter an event code')
      return
    }
    setFieldError(null)
    mutation.mutate(value)
  }

  return (
    <section className="bg-card border-border rounded-2xl border p-5">
      <h2 className="text-lg font-semibold tracking-[-0.02em]">Join an event</h2>
      <p className="text-muted-foreground mt-1 text-sm leading-relaxed">
        Have an invite? Enter the event code or scan the QR code shown at the event.
      </p>

      <form className="mt-4 flex gap-2" noValidate onSubmit={submit}>
        <TextInput
          aria-label="Event code"
          autoCapitalize="none"
          autoComplete="off"
          autoCorrect="off"
          className="min-w-0 flex-1"
          enterKeyHint="go"
          error={fieldError}
          id="event-code"
          onChange={(e) => {
            setCode(e.target.value)
            if (mutation.isError) mutation.reset()
          }}
          placeholder="Event code"
          spellCheck={false}
          suffix={
            <button
              aria-label="Scan QR code"
              className="text-lavender flex size-10 items-center justify-center rounded-lg"
              onClick={() => setScanning(true)}
              type="button"
            >
              <ScanLine className="size-5" />
            </button>
          }
          value={code}
        />
        <Button className="h-12 rounded-xl px-5" loading={mutation.isPending} type="submit">
          Join
        </Button>
      </form>

      {mutation.isError ? (
        <ErrorAlert className="mt-3">{joinErrorMessage(mutation.error)}</ErrorAlert>
      ) : null}
      {joinedName ? (
        <p
          className="text-success mt-3 flex items-center gap-2 text-sm font-medium"
          role="status"
          style={{ animation: 'fade-in 250ms ease-out' }}
        >
          <CircleCheck className="size-4 shrink-0" />
          You joined {joinedName}.
        </p>
      ) : null}

      {scanning ? (
        <QrScanner
          onClose={() => setScanning(false)}
          onResult={(value) => {
            setScanning(false)
            setCode(extractEventCode(value))
            setFieldError(null)
            mutation.reset()
          }}
        />
      ) : null}
    </section>
  )
}
