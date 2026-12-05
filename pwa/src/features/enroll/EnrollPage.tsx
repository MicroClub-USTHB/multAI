import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from '@tanstack/react-router'
import { clsx } from 'clsx'
import { type ReactNode, useEffect, useRef, useState } from 'react'

import { Icon } from '../../components/icons'
import { useSnackbar } from '../../components/snackbar'
import { CircularProgress } from '../../components/ui'
import { H_PAD, hc, ICON_SIZE, wc } from '../../lib/layout'
import { meKey } from '../auth/api'
import { enrollFace, PHOTO_TYPES, type PhotoType, preparePhoto, REQUIRED_COUNT } from './api'
import { type CameraState, useFrontCamera } from './camera'

type Photo = { blob: Blob; url: string }

function without<T>(record: Partial<Record<PhotoType, T>>, key: PhotoType) {
  const copy = { ...record }
  delete copy[key]
  return copy
}

const SUCCESS_DELAY_MS = 2000
const AUTO_ADVANCE_MS = 400

/** Port of face_enrollment/presentation/screens/face_enrollment_screen.dart. */
export function EnrollPage() {
  const snackbar = useSnackbar()
  const camera = useFrontCamera()
  const [page, setPage] = useState(0)
  const [photos, setPhotos] = useState<Partial<Record<PhotoType, Photo>>>({})
  const [loading, setLoading] = useState<PhotoType | null>(null)
  const [errors, setErrors] = useState<Partial<Record<PhotoType, string>>>({})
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
      enrollFace(PHOTO_TYPES.flatMap((t) => (photos[t.key] ? [photos[t.key]!.blob] : []))),
    onError: (error) => snackbar.showError(error.message),
  })

  const type = PHOTO_TYPES[page]
  const isLast = page === PHOTO_TYPES.length - 1
  const isOptional = page >= REQUIRED_COUNT
  const allRequiredDone = PHOTO_TYPES.every((t) => !t.required || photos[t.key])
  const canGoNext = Boolean(photos[type.key]) || isOptional
  const goTo = (target: number) => setPage(Math.max(0, Math.min(PHOTO_TYPES.length - 1, target)))

  /** PhotoSelected: process the shot, then move on to the next step after 400 ms. */
  const addPhoto = async (key: PhotoType, source: Blob) => {
    setLoading(key)
    setErrors((prev) => without(prev, key))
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
    } catch (error) {
      setErrors((prev) => ({ ...prev, [key]: (error as Error).message }))
    } finally {
      setLoading(null)
    }
  }

  const capture = async () => {
    try {
      await addPhoto(type.key, await camera.capture())
    } catch (error) {
      snackbar.showError((error as Error).message)
    }
  }

  const removePhoto = (key: PhotoType) =>
    setPhotos(({ [key]: removed, ...rest }) => {
      if (removed) URL.revokeObjectURL(removed.url)
      return rest
    })

  if (submit.isSuccess) return <SuccessScreen />

  return (
    <div className="bg-background pt-safe relative flex h-dvh flex-col">
      <header className="flex h-14 shrink-0 items-center justify-center">
        <h1 className="t-title-medium text-primary-text font-bold">Face Enrollment</h1>
      </header>

      <div className="shrink-0" style={{ padding: `12px ${H_PAD} 8px` }}>
        <EnrollmentProgress step={page} total={PHOTO_TYPES.length} />
      </div>

      <div
        className={clsx('flex min-h-0 flex-1 flex-col', submit.isPending && 'pointer-events-none')}
        key={page}
        style={{
          animation: 'fade-up 250ms ease-out both',
          paddingInline: H_PAD,
        }}
      >
        <div className="h-1" />
        <h2 className="t-title-medium text-primary-text text-center font-bold">{type.label}</h2>
        <p className="t-body-small text-primary-accent mt-0.5 truncate text-center font-medium">
          {type.instruction}
        </p>
        <div className="h-2.5" />
        <div className="min-h-0 flex-1">
          <CaptureArea
            camera={camera.state}
            error={errors[type.key]}
            isLoading={loading === type.key}
            onCapture={() => void capture()}
            onFile={(file) => void addPhoto(type.key, file)}
            onRemove={() => removePhoto(type.key)}
            onRetry={() => setErrors((prev) => without(prev, type.key))}
            onRetryCamera={() => void camera.retry()}
            photo={photos[type.key]}
            videoRef={camera.videoRef}
          />
        </div>
        <div className="h-2.5" />
        <ul>
          {type.tips.map((tip) => (
            <li className="mt-1 flex items-start gap-1.5" key={tip}>
              <Icon className="text-success mt-0.5 shrink-0" name="checkCircleOutline" size={14} />
              <span className="t-label-small text-secondary-text leading-[1.3]">{tip}</span>
            </li>
          ))}
        </ul>
        <div className="h-1" />
      </div>

      <button
        className="text-secondary-text/50 t-label-small mx-auto flex shrink-0 items-center gap-1 px-4 py-1.5"
        onClick={() => setPrivacyOpen(true)}
        type="button"
      >
        <Icon name="lockOutline" size={12} />
        Encrypted &amp; protected
      </button>

      <StepNavigation
        allRequiredDone={allRequiredDone}
        canGoNext={canGoNext}
        canGoPrevious={page > 0}
        isLast={isLast}
        isOptional={isOptional}
        isSubmitting={submit.isPending}
        onNext={() => goTo(page + 1)}
        onPrevious={() => goTo(page - 1)}
        onSubmit={() => submit.mutate()}
      />

      {submit.isPending ? <LoadingOverlay /> : null}
      {privacyOpen ? <PrivacySheet onClose={() => setPrivacyOpen(false)} /> : null}
    </div>
  )
}

/** widgets/enrollment_progress.dart */
function EnrollmentProgress({ step, total }: { step: number; total: number }) {
  const percent = ((step + 1) / total) * 100
  return (
    <div>
      <p className="t-label-large text-secondary-text font-semibold">
        Step {step + 1} of {total}
      </p>
      <div
        aria-valuemax={100}
        aria-valuemin={0}
        aria-valuenow={Math.round(percent)}
        className="bg-input-border mt-2 h-1 overflow-hidden rounded-sm"
        role="progressbar"
      >
        <div
          className="bg-primary-accent h-full transition-[width] duration-250 ease-[cubic-bezier(0.645,0.045,0.355,1)]"
          style={{ width: `${percent}%` }}
        />
      </div>
    </div>
  )
}

function CaptureArea({
  camera,
  error,
  isLoading,
  onCapture,
  onFile,
  onRemove,
  onRetry,
  onRetryCamera,
  photo,
  videoRef,
}: {
  camera: CameraState
  error?: string
  isLoading: boolean
  onCapture: () => void
  onFile: (file: File) => void
  onRemove: () => void
  onRetry: () => void
  onRetryCamera: () => void
  photo?: Photo
  videoRef: (el: HTMLVideoElement | null) => void
}) {
  const fileInput = useRef<HTMLInputElement>(null)
  const [viewing, setViewing] = useState(false)

  // PhotoSlot: captured, processing or failed.
  if (photo || isLoading || error) {
    return (
      <div
        className={clsx(
          'relative h-full overflow-hidden rounded-lg border-[1.5px] transition-colors duration-250',
          isLoading
            ? 'bg-photo-slot border-primary-accent'
            : error
              ? 'bg-error/8 border-error'
              : 'border-success',
        )}
      >
        {isLoading ? (
          <div className="flex h-full flex-col items-center justify-center">
            <CircularProgress className="text-primary-accent" size={28} strokeWidth={2.5} />
            <p className="t-label-medium text-secondary-text mt-3">Processing...</p>
          </div>
        ) : error ? (
          <button
            className="flex h-full w-full flex-col items-center justify-center px-4"
            onClick={onRetry}
            type="button"
          >
            <span className="bg-error/12 text-error rounded-full p-2.5">
              <Icon
                name="errorOutline"
                style={{
                  height: 'calc(var(--icon-size) * 1.3)',
                  width: 'calc(var(--icon-size) * 1.3)',
                }}
              />
            </span>
            <span className="t-label-medium text-error mt-2.5 font-semibold">Upload failed</span>
            <span className="t-label-small text-error/70 mt-1 line-clamp-2 text-center">
              {error}
            </span>
            <span className="t-label-small text-error/80 mt-2 flex items-center gap-1">
              <Icon name="refresh" size={14} />
              Tap to retry
            </span>
          </button>
        ) : photo ? (
          <>
            <button
              aria-label="View photo"
              className="h-full w-full"
              onClick={() => setViewing(true)}
              type="button"
            >
              <img
                alt=""
                className="h-full w-full rounded-lg object-contain"
                src={photo.url}
                style={{ animation: 'fade-in 250ms ease-out' }}
              />
            </button>
            <span
              className="bg-success absolute top-2.5 right-2.5 rounded-full p-1 text-white"
              style={{ animation: 'scale-in 250ms cubic-bezier(0.2, 0, 0, 1)' }}
            >
              <Icon
                name="check"
                style={{
                  height: 'calc(var(--icon-size) * 0.7)',
                  width: 'calc(var(--icon-size) * 0.7)',
                }}
              />
            </span>
            <button
              aria-label="Remove photo"
              className="absolute right-2.5 bottom-2.5 rounded-sm bg-black/54 p-2 text-white"
              onClick={onRemove}
              type="button"
            >
              <Icon name="deleteOutline" style={{ height: ICON_SIZE, width: ICON_SIZE }} />
            </button>
            {viewing ? <PhotoViewer onClose={() => setViewing(false)} url={photo.url} /> : null}
          </>
        ) : null}
      </div>
    )
  }

  if (camera.kind === 'denied') {
    return (
      <Notice
        action={
          <button
            className="bg-primary-accent t-label-large mt-5 rounded-md px-6 py-3 text-white"
            onClick={onRetryCamera}
            type="button"
          >
            Try Again
          </button>
        }
        icon="cameraAltOutlined"
        text="Camera access is needed to capture photos for face enrollment. Please enable it in your browser settings."
        title="Camera Permission Required"
      />
    )
  }

  if (camera.kind === 'error') {
    return <Notice icon="errorOutline" text={camera.message} title="Camera Error" />
  }

  // FaceCaptureArea: live preview (mirrored, like CameraPreview on the front lens).
  const live = camera.kind === 'ready'
  return (
    <div className="border-primary-accent/30 relative h-full overflow-hidden rounded-lg border">
      {camera.kind === 'unavailable' || camera.kind === 'starting' ? (
        <div className="bg-photo-slot text-secondary-text flex h-full items-center justify-center">
          <Icon name="cameraAltOutlined" size={48} />
        </div>
      ) : null}
      {camera.kind !== 'unavailable' ? (
        <video
          autoPlay
          className={clsx('h-full w-full -scale-x-100 object-cover', !live && 'hidden')}
          muted
          playsInline
          ref={videoRef}
        />
      ) : null}
      <div className="absolute inset-x-0 bottom-4 flex justify-center">
        <button
          aria-label="Take photo"
          className="size-16 rounded-full border-[3px] border-white/80 p-1"
          disabled={camera.kind === 'starting'}
          onClick={() => (camera.kind === 'unavailable' ? fileInput.current?.click() : onCapture())}
          type="button"
        >
          <span className="text-background flex h-full w-full items-center justify-center rounded-full bg-white">
            <Icon name="camera" size={28} />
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

/** _PermissionDeniedView / _CameraErrorView */
function Notice({
  action,
  icon,
  text,
  title,
}: {
  action?: ReactNode
  icon: 'cameraAltOutlined' | 'errorOutline'
  text: string
  title: string
}) {
  return (
    <div className="border-error/30 flex h-full items-center justify-center rounded-lg border p-6">
      <div className="flex flex-col items-center text-center">
        <span className="bg-error/12 text-error rounded-full p-4">
          <Icon name={icon} size={32} />
        </span>
        <p className="t-title-medium text-primary-text mt-4 font-bold">{title}</p>
        <p className="t-body-small text-secondary-text mt-2 leading-normal">{text}</p>
        {action}
      </div>
    </div>
  )
}

/** widgets/step_navigation.dart */
function StepNavigation({
  allRequiredDone,
  canGoNext,
  canGoPrevious,
  isLast,
  isOptional,
  isSubmitting,
  onNext,
  onPrevious,
  onSubmit,
}: {
  allRequiredDone: boolean
  canGoNext: boolean
  canGoPrevious: boolean
  isLast: boolean
  isOptional: boolean
  isSubmitting: boolean
  onNext: () => void
  onPrevious: () => void
  onSubmit: () => void
}) {
  const canSubmit = allRequiredDone && !isSubmitting
  const enabled = isLast ? canSubmit : canGoNext && !isSubmitting

  return (
    <nav
      className="bg-background border-divider/30 pb-safe shrink-0 border-t"
      style={{ paddingInline: H_PAD }}
    >
      <div className="flex items-center py-3">
        <button
          aria-hidden={!canGoPrevious}
          className={clsx(
            't-label-large text-primary-text/70 px-3 py-2.5 transition-opacity duration-150',
            !canGoPrevious && 'invisible opacity-0',
          )}
          disabled={!canGoPrevious || isSubmitting}
          onClick={onPrevious}
          type="button"
        >
          Previous
        </button>
        <div className="flex-1" />
        {isOptional && allRequiredDone && !isLast ? (
          <button
            className="t-label-medium text-primary-text/50 mr-2 px-2 py-2.5 underline"
            disabled={isSubmitting}
            onClick={onSubmit}
            type="button"
          >
            Skip
          </button>
        ) : null}
        <button
          className={clsx(
            'flex items-center gap-1.5 rounded-md px-5 py-3 transition-colors duration-150',
            enabled ? 'bg-primary-accent text-black shadow-sm' : 'bg-enroll-disabled text-white/60',
          )}
          disabled={!enabled}
          onClick={isLast ? onSubmit : onNext}
          type="button"
        >
          {isLast && isSubmitting ? (
            <CircularProgress className="text-black" size={20} strokeWidth={2.5} />
          ) : (
            <>
              <span className="t-label-large font-bold">
                {isLast ? (canSubmit ? 'Complete' : 'Upload Required') : 'Next'}
              </span>
              {!isLast || canSubmit ? (
                <Icon
                  name="arrowForward"
                  style={{
                    height: 'calc(var(--icon-size) * 0.8)',
                    width: 'calc(var(--icon-size) * 0.8)',
                  }}
                />
              ) : null}
            </>
          )}
        </button>
      </div>
    </nav>
  )
}

const LOADING_MESSAGES = [
  'Uploading your biometric data...',
  'Verifying photo quality...',
  'Encrypting your data...',
  'Almost finished...',
]

/** _LoadingOverlay: rotating message every 2 s over a dark scrim. */
function LoadingOverlay() {
  const [index, setIndex] = useState(0)
  useEffect(() => {
    const id = setInterval(() => setIndex((i) => (i + 1) % LOADING_MESSAGES.length), 2000)
    return () => clearInterval(id)
  }, [])
  return (
    <div
      aria-label="Uploading photos. Please wait."
      className="fixed inset-0 z-40 flex items-center justify-center bg-black/54"
      role="alertdialog"
    >
      <div aria-live="polite" className="flex flex-col items-center px-6 text-center">
        <span className="text-primary-accent" style={{ height: hc(48), width: hc(48) }}>
          <CircularProgress size={48} strokeWidth={3} />
        </span>
        <p
          className="t-title-large mt-4 font-bold text-white"
          key={index}
          style={{ animation: 'fade-in 250ms ease-out' }}
        >
          {LOADING_MESSAGES[index]}
        </p>
        <p className="t-body-small mt-1 text-white/70">
          Please wait while we process your enrollment.
        </p>
      </div>
    </div>
  )
}

/** _showPrivacySheet: modal bottom sheet on the surface colour. */
function PrivacySheet({ onClose }: { onClose: () => void }) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])
  return (
    <div
      className="fixed inset-0 z-50 mx-auto flex max-w-[480px] flex-col justify-end"
      role="dialog"
    >
      <button
        aria-label="Close"
        className="absolute inset-0 bg-black/54"
        onClick={onClose}
        style={{ animation: 'fade-in 200ms ease-out' }}
        type="button"
      />
      <div
        className="bg-surface pb-safe relative rounded-t-lg"
        style={{ animation: 'fade-up 250ms cubic-bezier(0.2, 0, 0, 1)' }}
      >
        <div className="p-6">
          <div className="flex items-center gap-3">
            <span className="bg-primary-accent/15 text-primary-accent rounded-sm p-2.5">
              <Icon name="lockOutline" size={22} />
            </span>
            <p className="t-title-medium text-primary-text font-bold">Your data is protected</p>
          </div>
          <p className="t-body-medium text-secondary-text mt-4 leading-normal">
            Biometric data is encrypted end-to-end. We never share your photos with third parties.
            Your face data is stored securely and used only for identity verification.
          </p>
        </div>
      </div>
    </div>
  )
}

/** PhotoSlot._openPhoto: full-screen black dialog with a close button. */
function PhotoViewer({ onClose, url }: { onClose: () => void; url: string }) {
  return (
    <div className="fixed inset-0 z-50 mx-auto max-w-[480px] bg-black" role="dialog">
      <img alt="" className="h-full w-full object-contain" src={url} />
      <button
        aria-label="Close photo"
        className="absolute p-2 text-white"
        onClick={onClose}
        style={{ right: wc(20), top: `calc(env(safe-area-inset-top) + ${hc(40)})` }}
        type="button"
      >
        <Icon name="close" size={30} />
      </button>
    </div>
  )
}

/** _SuccessScreen: then go to the app after 2 s, once the profile says "onboarded". */
function SuccessScreen() {
  const queryClient = useQueryClient()
  const navigate = useNavigate()

  useEffect(() => {
    const id = setTimeout(async () => {
      await queryClient.refetchQueries({ queryKey: meKey })
      await navigate({ replace: true, to: '/' })
    }, SUCCESS_DELAY_MS)
    return () => clearTimeout(id)
  }, [navigate, queryClient])

  return (
    <div
      aria-label="Enrollment complete"
      className="bg-background flex min-h-dvh items-center justify-center"
      style={{ animation: 'fade-in 500ms ease-out 240ms both' }}
    >
      <div
        className="flex flex-col items-center text-center"
        style={{ animation: 'scale-in 800ms ease-out both' }}
      >
        <div
          className="bg-success/15 text-success flex items-center justify-center rounded-full"
          style={{ height: wc(80), width: wc(80) }}
        >
          <Icon name="checkCircle" style={{ height: wc(48), width: wc(48) }} />
        </div>
        <h1 className="t-headline-medium text-primary-text font-bold" style={{ marginTop: hc(24) }}>
          Enrollment Complete!
        </h1>
        <p className="t-body-medium text-primary-text/70" style={{ marginTop: hc(8) }}>
          Your face profile has been saved.
        </p>
      </div>
    </div>
  )
}
