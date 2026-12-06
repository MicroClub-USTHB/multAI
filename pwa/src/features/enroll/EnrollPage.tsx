import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate } from '@tanstack/react-router'
import { clsx } from 'clsx'
import { Camera, CameraOff, CircleCheck, Lock, RotateCcw, ShieldCheck, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

import { BrandLogoMark } from '../../components/brand/BrandLogo'
import { Mascot } from '../../components/brand/Mascot'
import { Button, ErrorAlert, Spinner } from '../../components/ui'
import { meKey } from '../auth/api'
import { enrollFace, PHOTO_TYPES, type PhotoType, preparePhoto, REQUIRED_COUNT } from './api'
import { type CameraState, useFrontCamera } from './camera'

type Photo = { blob: Blob; url: string }

const AUTO_ADVANCE_MS = 400
const SUCCESS_DELAY_MS = 2000

/**
 * Face enrolment, one angle per step (3 required, 2 optional), with the front
 * camera live in the page. Styled like the web dashboard (dark navy theme).
 * With retake, an enrolled member replaces their face from the account page:
 * they can leave at any time, and the current face stays until they finish.
 */
export function EnrollPage({ retake = false }: { retake?: boolean }) {
  const camera = useFrontCamera()
  const [page, setPage] = useState(0)
  const [photos, setPhotos] = useState<Partial<Record<PhotoType, Photo>>>({})
  const [processing, setProcessing] = useState<PhotoType | null>(null)
  const [error, setError] = useState<null | string>(null)
  const [privacyOpen, setPrivacyOpen] = useState(false)
  const pageRef = useRef(page)
  const photosRef = useRef(photos)

  useEffect(() => {
    pageRef.current = page
    photosRef.current = photos
  })
  // Free the previews when leaving the screen.
  useEffect(
    () => () => Object.values(photosRef.current).forEach((p) => URL.revokeObjectURL(p.url)),
    [],
  )

  const submit = useMutation({
    mutationFn: () =>
      enrollFace(
        PHOTO_TYPES.flatMap((t) => (photos[t.key] ? [photos[t.key]!.blob] : [])),
        { retake },
      ),
  })

  const type = PHOTO_TYPES[page]
  const photo = photos[type.key]
  const isLast = page === PHOTO_TYPES.length - 1
  const isOptional = page >= REQUIRED_COUNT
  const allRequiredDone = PHOTO_TYPES.every((t) => !t.required || photos[t.key])
  const canGoNext = Boolean(photo) || isOptional

  const goTo = (target: number) => {
    setError(null)
    setPage(Math.max(0, Math.min(PHOTO_TYPES.length - 1, target)))
  }

  /** Processes a shot, then moves on to the next angle after a short pause. */
  const addPhoto = async (key: PhotoType, source: Blob) => {
    setProcessing(key)
    setError(null)
    try {
      const blob = await preparePhoto(source)
      setPhotos((prev) => {
        if (prev[key]) URL.revokeObjectURL(prev[key].url)
        return { ...prev, [key]: { blob, url: URL.createObjectURL(blob) } }
      })
      const scheduled = PHOTO_TYPES.findIndex((t) => t.key === key)
      if (scheduled < PHOTO_TYPES.length - 1) {
        setTimeout(() => {
          if (pageRef.current === scheduled) setPage(scheduled + 1)
        }, AUTO_ADVANCE_MS)
      }
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setProcessing(null)
    }
  }

  const capture = async () => {
    try {
      await addPhoto(type.key, await camera.capture())
    } catch (e) {
      setError((e as Error).message)
    }
  }

  const retakeShot = () =>
    setPhotos((prev) => {
      const copy = { ...prev }
      if (copy[type.key]) URL.revokeObjectURL(copy[type.key]!.url)
      delete copy[type.key]
      return copy
    })

  if (submit.isSuccess) return <SuccessScreen retake={retake} />

  const shownError = error ?? (submit.isError ? submit.error.message : null)

  return (
    <div className="app-dots-dark bg-background pt-safe relative flex h-dvh flex-col">
      {/* A step-by-step camera flow reads best as one column, whatever the screen. */}
      <div className="mx-auto flex min-h-0 w-full max-w-xl flex-1 flex-col">
        <header className="flex items-center justify-between px-6 py-4">
          <div className="flex items-center gap-2.5">
            <BrandLogoMark className="h-7 w-auto" />
            <span className="text-sm font-semibold">
              {retake ? 'Retake your face' : 'Face enrollment'}
            </span>
          </div>
          <div className="flex items-center gap-3">
            <span className="text-muted-foreground text-xs font-medium">
              Step {page + 1} of {PHOTO_TYPES.length}
            </span>
            {retake ? (
              <Link
                aria-label="Cancel and keep your current face"
                className="text-muted-foreground hover:text-foreground -mr-1.5 rounded-full p-1.5 transition-colors"
                to="/account"
              >
                <X className="size-5" />
              </Link>
            ) : null}
          </div>
        </header>

        <div aria-hidden className="flex gap-1.5 px-6">
          {PHOTO_TYPES.map((t, i) => (
            <span
              className={clsx(
                'h-1 flex-1 rounded-full transition-colors duration-300',
                photos[t.key] ? 'bg-lavender' : i === page ? 'bg-lavender/50' : 'bg-border',
              )}
              key={t.key}
            />
          ))}
        </div>

        <main
          className={clsx(
            'flex min-h-0 flex-1 flex-col px-6 pt-5',
            submit.isPending && 'pointer-events-none',
          )}
          key={page}
        >
          <div className="rise-in flex min-h-0 flex-1 flex-col">
            <div className="flex items-baseline justify-between gap-3">
              <h1 className="text-2xl leading-tight font-semibold tracking-[-0.03em]">
                {type.label}
              </h1>
              {isOptional ? (
                <span className="border-border text-muted-foreground rounded-full border px-2 py-0.5 text-xs font-medium">
                  Optional
                </span>
              ) : null}
            </div>
            <p className="text-muted-foreground mt-1 text-[15px]">{type.instruction}</p>
            {retake && page === 0 && !photo ? (
              <p className="border-lavender/20 bg-lavender/10 text-lavender mt-3 rounded-xl border px-3 py-2 text-[13px] leading-relaxed">
                Your current face stays until you tap Finish. Then we look for you in your
                events&apos; photos again.
              </p>
            ) : null}

            <div className="mt-4 min-h-0 flex-1">
              <CaptureArea
                camera={camera.state}
                onCapture={() => void capture()}
                onFile={(file) => void addPhoto(type.key, file)}
                onRetake={retakeShot}
                onRetryCamera={() => void camera.retry()}
                photo={photo}
                processing={processing === type.key}
                videoRef={camera.videoRef}
              />
            </div>

            <ul className="mt-4 space-y-1.5">
              {type.tips.map((tip) => (
                <li className="text-muted-foreground flex items-center gap-2 text-sm" key={tip}>
                  <CircleCheck className="text-success size-4 shrink-0" />
                  {tip}
                </li>
              ))}
            </ul>
            {shownError ? <ErrorAlert className="mt-3">{shownError}</ErrorAlert> : null}
          </div>
        </main>

        <button
          className="text-muted-foreground/70 mx-auto mt-3 flex items-center gap-1.5 px-4 py-1 text-xs font-medium"
          onClick={() => setPrivacyOpen(true)}
          type="button"
        >
          <Lock className="size-3" />
          Encrypted &amp; protected
        </button>

        <nav className="border-border bg-background pb-safe mt-2 border-t px-6">
          <div className="flex items-center gap-2 py-3">
            <Button
              className={clsx(page === 0 && 'invisible')}
              disabled={page === 0 || submit.isPending}
              onClick={() => goTo(page - 1)}
              variant="ghost"
            >
              Back
            </Button>
            <div className="flex-1" />
            {isOptional && allRequiredDone && !isLast ? (
              <Button disabled={submit.isPending} onClick={() => submit.mutate()} variant="ghost">
                Skip &amp; finish
              </Button>
            ) : null}
            {isLast ? (
              <Button
                className="min-w-28 px-5"
                disabled={!allRequiredDone}
                loading={submit.isPending}
                onClick={() => submit.mutate()}
              >
                {allRequiredDone ? 'Finish' : 'Photos required'}
              </Button>
            ) : (
              <Button
                className="min-w-28 px-5"
                disabled={!canGoNext || submit.isPending}
                onClick={() => goTo(page + 1)}
              >
                Next
              </Button>
            )}
          </div>
        </nav>
      </div>

      {submit.isPending ? <UploadingOverlay /> : null}
      {privacyOpen ? <PrivacySheet onClose={() => setPrivacyOpen(false)} /> : null}
    </div>
  )
}

function CaptureArea({
  camera,
  onCapture,
  onFile,
  onRetake,
  onRetryCamera,
  photo,
  processing,
  videoRef,
}: {
  camera: CameraState
  onCapture: () => void
  onFile: (file: File) => void
  onRetake: () => void
  onRetryCamera: () => void
  photo?: Photo
  processing: boolean
  videoRef: (el: HTMLVideoElement | null) => void
}) {
  const fileInput = useRef<HTMLInputElement>(null)
  const frame = 'bg-card relative h-full overflow-hidden rounded-2xl border'

  if (photo) {
    return (
      <div className={clsx(frame, 'border-success/60')}>
        <img
          alt="Your captured photo"
          className="h-full w-full object-cover"
          src={photo.url}
          style={{ animation: 'fade-in 250ms ease-out' }}
        />
        <span
          className="bg-success absolute top-3 right-3 flex items-center gap-1 rounded-full py-1 pr-2.5 pl-1.5 text-xs font-semibold text-white"
          style={{ animation: 'scale-in 250ms cubic-bezier(0.16, 1, 0.3, 1)' }}
        >
          <CircleCheck className="size-3.5" />
          Captured
        </span>
        <div className="absolute inset-x-0 bottom-4 flex justify-center">
          <Button
            className="bg-navy/70 text-paper backdrop-blur"
            onClick={onRetake}
            variant="secondary"
          >
            <RotateCcw className="size-4" />
            Retake
          </Button>
        </div>
      </div>
    )
  }

  if (camera.kind === 'denied' || camera.kind === 'error') {
    return (
      <div className={clsx(frame, 'flex flex-col items-center justify-center p-6 text-center')}>
        <span className="bg-destructive/15 text-destructive rounded-full p-3">
          <CameraOff className="size-6" />
        </span>
        <p className="mt-4 font-semibold">
          {camera.kind === 'denied' ? 'Camera access needed' : "Camera isn't available"}
        </p>
        <p className="text-muted-foreground mt-1.5 text-sm leading-relaxed">
          {camera.kind === 'denied'
            ? 'Allow the camera for this site in your browser settings, then try again.'
            : camera.message}
        </p>
        {camera.kind === 'denied' ? (
          <Button className="mt-5 px-5" onClick={onRetryCamera}>
            Try again
          </Button>
        ) : null}
      </div>
    )
  }

  const live = camera.kind === 'ready'
  return (
    <div className={frame}>
      {camera.kind !== 'unavailable' ? (
        <video
          autoPlay
          className={clsx('h-full w-full -scale-x-100 object-cover', !live && 'invisible')}
          muted
          playsInline
          ref={videoRef}
        />
      ) : null}
      {!live ? (
        <div className="text-muted-foreground absolute inset-0 flex flex-col items-center justify-center gap-2 text-sm">
          {camera.kind === 'starting' ? (
            <Spinner className="size-6" />
          ) : (
            <Camera className="size-10" />
          )}
          {camera.kind === 'unavailable' ? 'Use the button below to open your camera' : null}
        </div>
      ) : null}

      {/* Face guide */}
      <div
        aria-hidden
        className="border-lavender/50 pointer-events-none absolute top-[12%] left-1/2 aspect-[3/4] w-[62%] -translate-x-1/2 rounded-[50%] border-2 border-dashed"
      />

      <div className="absolute inset-x-0 bottom-5 flex justify-center">
        <button
          aria-label="Take photo"
          className="size-16 rounded-full border-[3px] border-white/85 p-1 transition-transform active:scale-95 disabled:opacity-60"
          disabled={camera.kind === 'starting' || processing}
          onClick={() => (camera.kind === 'unavailable' ? fileInput.current?.click() : onCapture())}
          type="button"
        >
          <span className="text-navy flex h-full w-full items-center justify-center rounded-full bg-white">
            {processing ? <Spinner className="size-5" /> : <Camera className="size-6" />}
          </span>
        </button>
      </div>

      {/* Without camera access in the page (http origin), fall back to the system camera. */}
      <input
        accept="image/*"
        capture="user"
        className="hidden"
        onChange={(e) => {
          const file = e.target.files?.[0]
          e.target.value = ''
          if (file) onFile(file)
        }}
        ref={fileInput}
        type="file"
      />
    </div>
  )
}

const UPLOAD_MESSAGES = [
  'Uploading your photos…',
  'Checking photo quality…',
  'Encrypting your face data…',
  'Almost done…',
]

function UploadingOverlay() {
  const [index, setIndex] = useState(0)
  useEffect(() => {
    const id = setInterval(() => setIndex((i) => (i + 1) % UPLOAD_MESSAGES.length), 2000)
    return () => clearInterval(id)
  }, [])
  return (
    <div
      aria-live="polite"
      className="bg-navy/90 fixed inset-0 z-40 flex flex-col items-center justify-center gap-6 px-6 text-center backdrop-blur-sm"
      role="status"
    >
      <div className="flex flex-col items-center">
        <div className="splash-hop">
          <Mascot className="h-24 w-auto" />
        </div>
        <div className="splash-shadow" />
      </div>
      <div>
        <p
          className="text-lg font-semibold"
          key={index}
          style={{ animation: 'fade-in 250ms ease-out' }}
        >
          {UPLOAD_MESSAGES[index]}
        </p>
        <p className="text-muted-foreground mt-1 text-sm">This only takes a few seconds.</p>
      </div>
    </div>
  )
}

function PrivacySheet({ onClose }: { onClose: () => void }) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])
  return (
    <div
      aria-modal
      className="fixed inset-0 z-50 flex flex-col justify-end md:items-center md:justify-center md:p-6"
      role="dialog"
    >
      <button
        aria-label="Close"
        className="absolute inset-0 bg-black/60"
        onClick={onClose}
        style={{ animation: 'fade-in 200ms ease-out' }}
        type="button"
      />
      {/* A bottom sheet on a phone, a centred card on a wider screen. */}
      <div className="bg-card border-border pb-safe relative w-full animate-[sheet-up_300ms_cubic-bezier(0.16,1,0.3,1)] rounded-t-2xl border-t md:max-w-md md:animate-[rise-in_200ms_ease-out] md:rounded-2xl md:border md:pb-0">
        <div className="p-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <span className="bg-lavender/15 text-lavender rounded-lg p-2">
                <ShieldCheck className="size-5" />
              </span>
              <p className="font-semibold">Your data is protected</p>
            </div>
            <button
              aria-label="Close"
              className="text-muted-foreground p-1"
              onClick={onClose}
              type="button"
            >
              <X className="size-5" />
            </button>
          </div>
          <p className="text-muted-foreground mt-4 text-[15px] leading-relaxed">
            Your face data is encrypted and only used to find you in Micro Club event photos. We
            never share your photos with third parties.
          </p>
        </div>
      </div>
    </div>
  )
}

/** Confirmation, then into the app once the profile reports the member as enrolled. */
function SuccessScreen({ retake }: { retake: boolean }) {
  const queryClient = useQueryClient()
  const navigate = useNavigate()

  useEffect(() => {
    const id = setTimeout(async () => {
      if (retake) {
        // The photos found for them changed: drop everything cached.
        await queryClient.invalidateQueries()
        await navigate({ replace: true, to: '/gallery' })
        return
      }
      await queryClient.refetchQueries({ queryKey: meKey })
      await navigate({ replace: true, to: '/' })
    }, SUCCESS_DELAY_MS)
    return () => clearTimeout(id)
  }, [navigate, queryClient, retake])

  return (
    <div className="app-dots-dark bg-background flex min-h-dvh flex-col items-center justify-center px-6 text-center">
      <div className="rise-in flex flex-col items-center">
        <Mascot className="h-24 w-auto" />
        <span className="bg-success/15 text-success mt-6 flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold">
          <CircleCheck className="size-3.5" />
          {retake ? 'Face updated' : 'Enrollment complete'}
        </span>
        <h1 className="mt-4 text-[2rem] leading-tight font-semibold tracking-[-0.03em]">
          You&apos;re all set.
        </h1>
        <p className="text-muted-foreground mt-2 text-[15px]">
          {retake
            ? 'Your gallery now shows the photos we find with your new face.'
            : "We'll find you in every event photo."}
        </p>
      </div>
    </div>
  )
}
