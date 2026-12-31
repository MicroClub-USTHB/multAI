import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from '@tanstack/react-router'
import { CircleAlert, Link as LinkIcon, ScanLine } from 'lucide-react'
import { type FormEvent, useRef, useState } from 'react'

import { Dialog } from '../../components/Dialog'
import { Button, CtaButton, ErrorAlert, TextInput } from '../../components/ui'
import { ApiError } from '../../lib/api'
import { extractEventCode, joinEvent } from './api'
import { QrScanner } from './QrScanner'
import { refreshAfterJoin } from './refreshAfterJoin'

type Source = 'qr' | 'url'

/**
 * Figma ui / home page, "Join Event" card: a URL box (paste a link or a code)
 * and a "Scan QR code" box, split by "Or". An unknown event opens the Figma
 * "Invalid URL" / "Invalid QR Code" dialog; joining opens the event.
 */
export function JoinEventCard() {
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const input = useRef<HTMLInputElement>(null)
  const [code, setCode] = useState('')
  const [fieldError, setFieldError] = useState<null | string>(null)
  const [scanning, setScanning] = useState(false)
  const [invalid, setInvalid] = useState<null | Source>(null)

  const mutation = useMutation({
    mutationFn: ({ value }: { source: Source; value: string }) => joinEvent(value),
    onError: (error, { source }) => {
      if (error instanceof ApiError && error.status === 404) setInvalid(source)
    },
    onSuccess: async ({ event_id }) => {
      setCode('')
      await refreshAfterJoin(queryClient)
      await navigate({ params: { eventId: event_id }, to: '/events/$eventId' })
    },
  })

  const submit = (event: FormEvent) => {
    event.preventDefault()
    const value = extractEventCode(code)
    if (!value) {
      setFieldError('Paste the event link or code.')
      return
    }
    setFieldError(null)
    mutation.mutate({ source: 'url', value })
  }

  const otherError =
    mutation.isError && !(mutation.error instanceof ApiError && mutation.error.status === 404)
      ? mutation.error instanceof ApiError && mutation.error.status === 403
        ? 'You’ve already joined this event.'
        : mutation.error.message
      : null

  return (
    <section className="bg-card relative z-10 rounded-2xl px-5 py-[30px] shadow-sm">
      <div className="mb-7 text-center">
        <h1 className="text-primary text-4xl font-semibold tracking-[-0.02em]">Join Event</h1>
        <p className="text-muted-foreground mt-2 text-base font-medium">
          Enter an event link or scan a QR code
        </p>
      </div>

      <form
        className="bg-muted border-border space-y-5 rounded-lg border px-[18px] py-5"
        noValidate
        onSubmit={submit}
      >
        <OptionHeading
          icon={LinkIcon}
          subtitle="Paste the event link below"
          title="Join with a URL"
        />
        <TextInput
          aria-label="Event link or code"
          autoCapitalize="none"
          autoComplete="off"
          autoCorrect="off"
          enterKeyHint="go"
          error={fieldError}
          id="event-code"
          onChange={(e) => {
            setCode(e.target.value)
            if (mutation.isError) mutation.reset()
          }}
          placeholder="Enter a url"
          ref={input}
          spellCheck={false}
          value={code}
        />
        <CtaButton label="Join Event" loading={mutation.isPending} type="submit" />
        {otherError ? <ErrorAlert>{otherError}</ErrorAlert> : null}
      </form>

      <div className="text-muted-foreground my-3 flex items-center gap-2.5 text-sm font-semibold">
        <span className="bg-border h-px flex-1" />
        Or
        <span className="bg-border h-px flex-1" />
      </div>

      <button
        className="bg-muted border-border hover:border-ring w-full rounded-lg border px-[18px] py-5 text-left transition-[border-color,transform] active:scale-[0.99]"
        onClick={() => setScanning(true)}
        type="button"
      >
        <OptionHeading icon={ScanLine} subtitle="Open your camera to scan" title="Scan QR code" />
      </button>

      {scanning ? (
        <QrScanner
          onClose={() => setScanning(false)}
          onResult={(value) => {
            setScanning(false)
            mutation.mutate({ source: 'qr', value: extractEventCode(value) })
          }}
        />
      ) : null}

      {invalid ? (
        <Dialog
          description={`We couldn’t find the event linked to your ${invalid === 'qr' ? 'QR code' : 'URL'}. Please try again.`}
          footer={
            <>
              <Button onClick={() => setInvalid(null)} variant="secondary">
                Cancel
              </Button>
              <Button
                onClick={() => {
                  setInvalid(null)
                  mutation.reset()
                  if (invalid === 'qr') setScanning(true)
                  else input.current?.select()
                }}
              >
                Try again
              </Button>
            </>
          }
          icon={CircleAlert}
          onClose={() => setInvalid(null)}
          title={invalid === 'qr' ? 'Invalid QR Code' : 'Invalid URL'}
          tone="destructive"
        />
      ) : null}
    </section>
  )
}

/** Icon in a lavender circle, a short divider, then a title and a hint. */
function OptionHeading({
  icon: Icon,
  subtitle,
  title,
}: {
  icon: typeof LinkIcon
  subtitle: string
  title: string
}) {
  return (
    <div className="flex items-center">
      <span className="bg-secondary border-background ml-3 flex size-[50px] shrink-0 items-center justify-center rounded-full border">
        <Icon aria-hidden className="text-primary size-7" strokeWidth={1.75} />
      </span>
      <span aria-hidden className="bg-border mx-4 h-14 w-px" />
      <span className="min-w-0">
        <span className="text-foreground block text-lg font-semibold">{title}</span>
        <span className="text-muted-foreground block text-sm">{subtitle}</span>
      </span>
    </div>
  )
}
