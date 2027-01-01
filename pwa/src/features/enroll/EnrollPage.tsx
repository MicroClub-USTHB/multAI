import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate } from '@tanstack/react-router'
import { clsx } from 'clsx'
import {
  Camera,
  CameraOff,
  CircleCheck,
  CircleX,
  Lock,
  RotateCcw,
  ShieldCheck,
  X,
} from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'

import faceMask from '../../assets/figma/enroll/face-mask.svg'
import glasses from '../../assets/figma/enroll/glasses.svg'
import light from '../../assets/figma/enroll/light.svg'
import question from '../../assets/figma/enroll/question.svg'
import { Mascot } from '../../components/brand/Mascot'
import { Button, CtaButton, ErrorAlert, SegmentedTabs, Spinner } from '../../components/ui'
import { DeleteAccountDialog } from '../account/LeaveDialogs'
import { meKey } from '../auth/api'
import { enrollFace, PHOTO_TYPES, type PhotoType, preparePhoto } from './api'
import { useFrontCamera } from './camera'

type Shot = { blob: Blob; name: string; url: string }
type Attempt = { error: string } | { shot: Shot }

const SUCCESS_DELAY_MS = 2000
const AUTO_ADVANCE_MS = 600

/** Figma "Photo verification" tabs: the three required angles. */
const ANGLES = PHOTO_TYPES.filter((t) => t.required)
const HINTS: Record<string, string> = {
  frontal: 'Face the camera, good light, no sunglasses.',
  leftProfile: 'Turn your head a little to the left.',
  rightProfile: 'Turn your head a little to the right.',
}
const TAB_LABELS: Record<string, string> = {
  frontal: 'Front profile',
  leftProfile: 'Left profile',
  rightProfile: 'Right profile',
}

/**
 * Figma ui / picture upload. First "Ready to take a selfie?" with three tips,
 * then "Photo verification": Front / Left / Right tabs, one "Your picture"
 * card per angle (Open camera → Picture verified / not verified), and
 * "Get started" once all three are in. "Verified" means the photo passed the
 * local checks (format, size); the face itself is checked when the photos are
 * sent (a per-photo check needs the backend, issue #148).
 * With `retake`, an enrolled member replaces their face from Profile and can
 * leave at any time; the current face stays until they finish.
 */
export function EnrollPage({ retake = false }: { retake?: boolean }) {
  const [ready, setReady] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const stay = useCallback(() => setDeleting(false), [])
  const [tab, setTab] = useState<PhotoType>(ANGLES[0].key)
  const [attempts, setAttempts] = useState<Partial<Record<PhotoType, Attempt>>>({})
  const [privacyOpen, setPrivacyOpen] = useState(false)
  const attemptsRef = useRef(attempts)

  useEffect(() => {
    attemptsRef.current = attempts
  })
  // Free the previews when leaving the screen.
  useEffect(
    () => () =>
      Object.values(attemptsRef.current).forEach(
        (a) => a && 'shot' in a && URL.revokeObjectURL(a.shot.url),
      ),
    [],
  )

  const shots = ANGLES.flatMap((t) => {
    const a = attempts[t.key]
    return a && 'shot' in a ? [a.shot] : []
  })
  const allDone = shots.length === ANGLES.length

  const submit = useMutation({
    mutationFn: () =>
      enrollFace(
        shots.map((shot) => shot.blob),
        { retake },
      ),
  })

  const addPhoto = async (key: PhotoType, source: Blob, name: string) => {
    try {
      const blob = await preparePhoto(source)
      setAttempts((prev) => {
        const old = prev[key]
        if (old && 'shot' in old) URL.revokeObjectURL(old.shot.url)
        return { ...prev, [key]: { shot: { blob, name, url: URL.createObjectURL(blob) } } }
      })
      const index = ANGLES.findIndex((t) => t.key === key)
      if (index < ANGLES.length - 1) {
        setTimeout(
          () => setTab((current) => (current === key ? ANGLES[index + 1].key : current)),
          AUTO_ADVANCE_MS,
        )
      }
    } catch (e) {
      setAttempts((prev) => ({ ...prev, [key]: { error: (e as Error).message } }))
    }
  }

  const clear = (key: PhotoType) =>
    setAttempts((prev) => {
      const old = prev[key]
      if (old && 'shot' in old) URL.revokeObjectURL(old.shot.url)
      const copy = { ...prev }
      delete copy[key]
      return copy
    })

  if (submit.isSuccess) return <SuccessScreen retake={retake} />

  const closeLink = retake ? (
    <Link
      aria-label="Cancel and keep your current face"
      className="text-muted-foreground hover:text-foreground hover:bg-muted absolute top-4 right-4 rounded-full p-2 transition-colors"
      to="/account"
    >
      <X className="size-5" />
    </Link>
  ) : null

  if (!ready) {
    return (
      <div className="bg-background pt-safe pb-safe relative flex min-h-dvh flex-col items-center px-6">
        {closeLink}
        {deleting ? <DeleteAccountDialog onClose={stay} /> : null}
        <div className="stagger flex w-full max-w-[375px] flex-1 flex-col pt-14 pb-8">
          <h1 className="text-primary text-center text-2xl font-semibold">
            Ready to take a selfie?
          </h1>
          <div className="relative mx-auto mt-14 h-[173.5px] w-[170px]">
            <Mascot className="h-[173.5px] w-[170px]" />
            <img
              alt=""
              className="absolute -top-0.5 left-[calc(50%+76px)] h-[52.5px] w-[46.3px] origin-bottom-left rotate-[5.85deg] animate-[question-bob_2.4s_ease-in-out_infinite]"
              src={question}
            />
          </div>
          <ul className="mt-auto space-y-[15px] pt-12">
            <Tip
              accessory={{
                className: 'top-[25.4px] left-[0.8px] h-[27.7px] w-[51.1px]',
                src: faceMask,
              }}
            >
              Remove anything that covers your face.
            </Tip>
            <Tip
              accessory={{
                className: 'top-[20px] -left-[0.8px] h-[16.4px] w-[53.8px]',
                src: glasses,
              }}
            >
              Take off your glasses to prevent glare or reflections.
            </Tip>
            <Tip
              accessory={{
                className: '-top-[3px] -left-[5px] h-[51.3px] w-[36.2px] rotate-[51deg] opacity-80',
                src: light,
              }}
            >
              Take your selfie in a well-lit space.
            </Tip>
          </ul>
          <CtaButton className="mt-10" label="I’m ready" onClick={() => setReady(true)} />
          {/* Without a face there is no Profile page to delete the account from. */}
          {retake ? null : (
            <button
              className="text-muted-foreground hover:text-destructive mx-auto mt-5 text-sm font-medium underline-offset-4 transition-colors hover:underline"
              onClick={() => setDeleting(true)}
              type="button"
            >
              Delete your account
            </button>
          )}
        </div>
      </div>
    )
  }

  const angle = ANGLES.find((t) => t.key === tab) ?? ANGLES[0]
  const attempt = attempts[angle.key]
  const shownError = submit.isError ? submit.error.message : null

  return (
    <div className="bg-background pt-safe pb-safe relative flex min-h-dvh flex-col items-center px-6">
      {closeLink}
      <div className="flex w-full max-w-[375px] flex-1 flex-col pt-14 pb-8 md:max-w-[440px]">
        <h1 className="text-primary text-3xl font-semibold">Photo verification</h1>
        <p className="text-muted-foreground mt-2 text-sm">
          We need your picture, so we can use it to find the event pictures you appear in.
        </p>

        <div className="mt-10">
          <SegmentedTabs
            onChange={setTab}
            options={ANGLES.map((t) => ({
              label: `${attempts[t.key] && 'shot' in attempts[t.key]! ? '✓ ' : ''}${TAB_LABELS[t.key]}`,
              value: t.key,
            }))}
            value={angle.key}
          />
        </div>

        <section
          className="bg-card border-border mt-8 rounded-lg border p-4 shadow-xs"
          key={angle.key}
        >
          <h2 className="text-foreground font-sans text-lg font-medium">Your picture</h2>
          <p className="text-muted-foreground mt-1 text-xs">{HINTS[angle.key]}</p>
          <div className="mt-6">
            <PictureSlot
              attempt={attempt}
              key={angle.key}
              onClear={() => clear(angle.key)}
              onPhoto={(blob, name) => void addPhoto(angle.key, blob, name)}
            />
          </div>
        </section>

        {shownError ? <ErrorAlert className="mt-4">{shownError}</ErrorAlert> : null}

        <div className="mt-auto pt-10">
          <CtaButton
            className="disabled:bg-muted disabled:border-border disabled:text-muted-foreground disabled:opacity-100"
            disabled={!allDone}
            label="Get started"
            loading={submit.isPending}
            onClick={() => submit.mutate()}
          />
          <button
            className="text-muted-foreground mx-auto mt-3 flex items-center gap-1.5 px-4 py-1 text-xs font-medium"
            onClick={() => setPrivacyOpen(true)}
            type="button"
          >
            <Lock className="size-3" />
            Encrypted &amp; protected
          </button>
        </div>
      </div>

      {submit.isPending ? <UploadingOverlay /> : null}
      {privacyOpen ? <PrivacySheet onClose={() => setPrivacyOpen(false)} /> : null}
    </div>
  )
}

/** A Figma tip row: a framed mini mascot wearing the accessory, a red ✕, and the text. */
function Tip({
  accessory,
  children,
}: {
  accessory: { className: string; src: string }
  children: string
}) {
  return (
    <li className="flex items-center gap-2">
      <span className="relative h-[77px] w-[70px] shrink-0">
        <span className="border-ring absolute top-0 left-0 size-[70px] overflow-hidden rounded-[4px] border-[0.5px]">
          <span className="absolute top-1/2 left-1/2 h-[53px] w-[52px] -translate-x-1/2 -translate-y-1/2">
            <Mascot className="h-[53px] w-[52px]" float={false} />
            <img
              alt=""
              className={clsx('absolute max-w-none', accessory.className)}
              src={accessory.src}
            />
          </span>
        </span>
        <span className="bg-destructive absolute top-[65px] left-[27px] flex size-4 items-center justify-center rounded-full">
          <X className="size-3 text-white" strokeWidth={3} />
        </span>
      </span>
      <p className="text-foreground text-lg">{children}</p>
    </li>
  )
}

/**
 * The dashed Figma drop zone: "Open camera", then the live camera with a
 * shutter, then "Picture verified" (with Retake) or "Picture not verified"
 * (with Try again). Without camera access it opens the system camera.
 */
function PictureSlot({
  attempt,
  onClear,
  onPhoto,
}: {
  attempt?: Attempt
  onClear: () => void
  onPhoto: (blob: Blob, name: string) => void
}) {
  const [cameraOpen, setCameraOpen] = useState(false)
  const zone =
    'border-ring bg-muted relative flex aspect-[219/178] w-full flex-col items-center justify-center overflow-hidden rounded-md border border-dashed text-center'

  if (attempt && 'shot' in attempt) {
    return (
      <div className={zone}>
        <img
          alt=""
          className="absolute inset-0 size-full object-cover opacity-15"
          src={attempt.shot.url}
        />
        <span className="bg-success/10 border-success/20 relative flex size-9 animate-[scale-in_300ms_cubic-bezier(0.16,1,0.3,1)] items-center justify-center rounded-md border">
          <CircleCheck className="text-success size-5" />
        </span>
        <p className="text-success relative mt-3 text-sm font-medium">Picture verified</p>
        <p className="text-muted-foreground relative text-xs">{attempt.shot.name}</p>
        <Button className="relative mt-3" onClick={onClear} size="sm" variant="secondary">
          <RotateCcw className="size-3.5" />
          Retake
        </Button>
      </div>
    )
  }

  if (attempt && 'error' in attempt) {
    return (
      <div className={zone}>
        <span className="bg-destructive/10 border-destructive/20 flex size-9 animate-[scale-in_300ms_cubic-bezier(0.16,1,0.3,1)] items-center justify-center rounded-md border">
          <CircleX className="text-destructive size-5" />
        </span>
        <p className="text-destructive mt-3 text-sm font-medium">Picture not verified</p>
        <p className="text-muted-foreground max-w-[80%] text-xs">{attempt.error}</p>
        <Button className="mt-3" onClick={onClear} size="sm" variant="secondary">
          Try again
        </Button>
      </div>
    )
  }

  if (cameraOpen)
    return <LiveCamera onClose={() => setCameraOpen(false)} onPhoto={onPhoto} zone={zone} />

  return (
    <div className={zone}>
      <Button onClick={() => setCameraOpen(true)} size="sm">
        <Camera className="size-3.5" />
        Open camera
      </Button>
    </div>
  )
}

function LiveCamera({
  onClose,
  onPhoto,
  zone,
}: {
  onClose: () => void
  onPhoto: (blob: Blob, name: string) => void
  zone: string
}) {
  const camera = useFrontCamera()
  const fileInput = useRef<HTMLInputElement>(null)
  const [busy, setBusy] = useState(false)
  const name = `selfie-${new Date().toISOString().slice(11, 19).replace(/:/g, '')}.jpg`

  // No camera API in the page (http origin, old browser): go straight to the system camera.
  useEffect(() => {
    if (camera.state.kind === 'unavailable') fileInput.current?.click()
  }, [camera.state.kind])

  const picker = (
    <input
      accept="image/*"
      capture="user"
      className="hidden"
      onChange={(e) => {
        const file = e.target.files?.[0]
        e.target.value = ''
        if (file) onPhoto(file, file.name)
        else onClose()
      }}
      ref={fileInput}
      type="file"
    />
  )

  if (camera.state.kind === 'denied' || camera.state.kind === 'error') {
    return (
      <div className={zone}>
        <CameraOff className="text-destructive size-6" />
        <p className="text-foreground mt-2 text-sm font-medium">
          {camera.state.kind === 'denied' ? 'Camera access needed' : 'Camera isn’t available'}
        </p>
        <p className="text-muted-foreground max-w-[80%] text-xs">
          {camera.state.kind === 'denied'
            ? 'Allow the camera for this site, or pick a photo instead.'
            : camera.state.message}
        </p>
        <div className="mt-3 flex gap-2">
          {camera.state.kind === 'denied' ? (
            <Button onClick={() => void camera.retry()} size="sm">
              Try again
            </Button>
          ) : null}
          <Button onClick={() => fileInput.current?.click()} size="sm" variant="secondary">
            Pick a photo
          </Button>
        </div>
        {picker}
      </div>
    )
  }

  return (
    <div className={clsx(zone, 'bg-foreground border-solid')}>
      <video
        autoPlay
        className={clsx(
          'absolute inset-0 size-full -scale-x-100 object-cover',
          camera.state.kind !== 'ready' && 'invisible',
        )}
        muted
        playsInline
        ref={camera.videoRef}
      />
      {camera.state.kind !== 'ready' ? <Spinner className="size-6 text-white" /> : null}
      <span
        aria-hidden
        className="pointer-events-none absolute top-[8%] left-1/2 aspect-[3/4] h-[78%] -translate-x-1/2 rounded-[50%] border-2 border-dashed border-white/60"
      />
      <button
        aria-label="Close camera"
        className="absolute top-2 right-2 rounded-full bg-black/40 p-1.5 text-white"
        onClick={onClose}
        type="button"
      >
        <X className="size-4" />
      </button>
      <button
        aria-label="Take photo"
        className="absolute bottom-3 left-1/2 size-14 -translate-x-1/2 rounded-full border-[3px] border-white/85 p-1 transition-transform active:scale-95 disabled:opacity-60"
        disabled={camera.state.kind !== 'ready' || busy}
        onClick={async () => {
          setBusy(true)
          try {
            onPhoto(await camera.capture(), name)
          } finally {
            setBusy(false)
          }
        }}
        type="button"
      >
        <span className="text-primary flex size-full items-center justify-center rounded-full bg-white">
          {busy ? <Spinner className="size-5" /> : <Camera className="size-5" />}
        </span>
      </button>
      {picker}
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
      className="bg-background/90 fixed inset-0 z-40 flex flex-col items-center justify-center gap-6 px-6 text-center backdrop-blur-sm"
      role="status"
    >
      <div className="flex flex-col items-center">
        <div className="splash-hop">
          <Mascot className="h-24 w-auto" float={false} mood="up" />
        </div>
        <div className="splash-shadow" />
      </div>
      <div>
        <p
          className="text-primary text-lg font-semibold"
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
              <span className="bg-secondary text-primary rounded-lg p-2">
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
    <div className="bg-background flex min-h-dvh flex-col items-center justify-center px-6 text-center">
      <div className="stagger flex flex-col items-center">
        <Mascot className="h-32 w-auto" />
        <span className="bg-success/10 text-success mt-6 flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold">
          <CircleCheck className="size-3.5" />
          {retake ? 'Face updated' : 'Picture verified'}
        </span>
        <h1 className="text-primary mt-4 text-3xl font-semibold">You’re all set.</h1>
        <p className="text-muted-foreground mt-2 text-base">
          {retake
            ? 'Your gallery now shows the photos we find with your new face.'
            : 'We’ll find you in every event photo.'}
        </p>
      </div>
    </div>
  )
}
