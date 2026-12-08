import { ChevronLeft, ChevronRight, Download, Share, X } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'

import { Portal } from '../../components/Portal'
import { Spinner } from '../../components/ui'
import { canDisplay, fetchPhotoBlob, isServerCopy, type Photo, photoFileName } from './api'
import { peekThumbnail } from './thumbnails'

const TAKEN = new Intl.DateTimeFormat('en-US', {
  day: 'numeric',
  hour: 'numeric',
  minute: '2-digit',
  month: 'short',
  year: 'numeric',
})

type Loaded = { blob: Blob; id: string; url: string }

/** iPhone/iPad, including iPadOS that reports itself as a Mac. */
const IS_IOS =
  typeof navigator !== 'undefined' &&
  (/iPad|iPhone|iPod/.test(navigator.userAgent) ||
    (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1))

/** Saves a blob as a file. `<a download>` is ignored by iOS, so it opens there instead. */
function saveBlob(blob: Blob, fileName: string) {
  const url = URL.createObjectURL(blob)
  if (IS_IOS) {
    window.open(url, '_blank') ?? (window.location.href = url)
  } else {
    const link = document.createElement('a')
    link.href = url
    link.download = fileName
    link.rel = 'noopener'
    link.style.display = 'none'
    document.body.append(link)
    link.click()
    link.remove()
  }
  // Give the browser time to start reading the file before it is released.
  setTimeout(() => URL.revokeObjectURL(url), 60_000)
}

/**
 * The photo on screen, in two steps: the 1600 px copy first, so it shows
 * fast, then the original, which replaces it (full detail for zoom) and is
 * what Download and Share hand over. The original is fetched straight away
 * because iOS only shares a file that is ready when the button is tapped.
 * Only the photo on screen is held in memory.
 */
function useFullPhoto(photo: Photo | undefined) {
  const [medium, setMedium] = useState<Loaded | null>(null)
  const [original, setOriginal] = useState<Loaded | null>(null)
  const [failed, setFailed] = useState<null | string>(null)

  useEffect(() => {
    if (!photo) return
    const controller = new AbortController()
    const urls: string[] = []
    const keep = (blob: Blob): Loaded => {
      const url = URL.createObjectURL(blob)
      urls.push(url)
      return { blob, id: photo.id, url }
    }
    void (async () => {
      let shown = false
      try {
        const copy = await fetchPhotoBlob(photo.id, 'medium', controller.signal)
        if (!isServerCopy(copy)) {
          // No smaller copy: this already is the original.
          setOriginal(keep(copy))
          return
        }
        setMedium(keep(copy))
        shown = true
      } catch {
        if (controller.signal.aborted) return
      }
      try {
        setOriginal(keep(await fetchPhotoBlob(photo.id, 'original', controller.signal)))
      } catch {
        if (!controller.signal.aborted && !shown) setFailed(photo.id)
      }
    })()
    return () => {
      controller.abort()
      urls.forEach((url) => URL.revokeObjectURL(url))
    }
  }, [photo])

  const current = (loaded: Loaded | null) => (loaded?.id === photo?.id ? loaded : null)
  const originalNow = current(original)
  const mediumNow = current(medium)
  // An original the browser can't show (HEIC outside Safari) stays behind
  // its copy on screen, and is still what gets downloaded.
  const screen =
    originalNow && (canDisplay(originalNow.blob.type) || !mediumNow) ? originalNow : mediumNow

  return { error: failed === photo?.id, medium: mediumNow, original: originalNow, screen }
}

/**
 * Full-screen viewer (photo_preview_screen.dart): swipe or arrow keys to move,
 * double-tap to zoom, download, and share (which is how iPhones save to Photos).
 */
export function PhotoViewer({
  eventName,
  index,
  onClose,
  onIndexChange,
  photos,
}: {
  eventName?: (photo: Photo) => string | undefined
  index: number
  onClose: () => void
  onIndexChange: (index: number) => void
  photos: Photo[]
}) {
  const photo = photos[index]
  const { error, medium, original: loaded, screen } = useFullPhoto(photo)
  const [saving, setSaving] = useState(false)
  const [zoomed, setZoomed] = useState(false)
  const [notice, setNotice] = useState<null | string>(null)
  const touchStart = useRef<null | { x: number; y: number }>(null)
  const lastTap = useRef(0)
  const closeButton = useRef<HTMLButtonElement>(null)

  const go = useCallback(
    (to: number) => {
      if (to < 0 || to >= photos.length) return
      setZoomed(false)
      setNotice(null)
      onIndexChange(to)
    },
    [onIndexChange, photos.length],
  )

  useEffect(() => {
    closeButton.current?.focus()
    const overflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => {
      document.body.style.overflow = overflow
    }
  }, [])

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose()
      if (event.key === 'ArrowLeft') go(index - 1)
      if (event.key === 'ArrowRight') go(index + 1)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [go, index, onClose])

  if (!photo) return null

  const fileName = loaded ? photoFileName(photo, loaded.blob.type) : ''
  const file = loaded ? new File([loaded.blob], fileName, { type: loaded.blob.type }) : null
  const canShare = Boolean(file && navigator.canShare?.({ files: [file] }))
  const placeholder = peekThumbnail(photo.id)
  const name = eventName?.(photo)

  const download = async () => {
    if (!photo || saving) return
    setSaving(true)
    setNotice('Downloading…')
    try {
      // The original, if it is already here; otherwise fetch it now, and fall
      // back to the copy on screen so the button always gives the user a file.
      let blob = loaded?.blob
      if (!blob) {
        try {
          blob = await fetchPhotoBlob(photo.id, 'original')
        } catch {
          blob = medium?.blob
        }
      }
      if (!blob) {
        setNotice("This photo couldn't be downloaded. Check your connection and try again.")
        return
      }
      // On iPhone, the share sheet is how a photo is saved to Photos.
      const iosFile = new File([blob], photoFileName(photo, blob.type), { type: blob.type })
      if (IS_IOS && navigator.canShare?.({ files: [iosFile] })) {
        try {
          await navigator.share({ files: [iosFile] })
          setNotice(null)
          return
        } catch (err) {
          if (err instanceof DOMException && err.name === 'AbortError') {
            setNotice(null)
            return
          }
        }
      }
      saveBlob(blob, photoFileName(photo, blob.type))
      setNotice('Saved to your downloads.')
    } finally {
      setSaving(false)
    }
  }

  const share = async () => {
    if (!file) return
    try {
      await navigator.share({ files: [file] })
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') return
      setNotice('Sharing is not available here. Use Download instead.')
    }
  }

  return (
    <Portal>
      <div
        aria-label="Photo viewer"
        aria-modal
        className="fixed inset-0 z-50 flex animate-[fade-in_150ms_ease-out] flex-col bg-black text-white"
        role="dialog"
      >
        <header className="pt-safe absolute inset-x-0 top-0 z-10 flex items-center justify-between bg-gradient-to-b from-black/70 to-transparent px-2 pb-6">
          <button
            aria-label="Close"
            className="rounded-full p-3 transition-colors hover:bg-white/10"
            onClick={onClose}
            ref={closeButton}
            type="button"
          >
            <X className="size-6" />
          </button>
          <span className="text-sm font-medium text-white/80 tabular-nums">
            {index + 1} / {photos.length}
          </span>
          <span className="size-12" />
        </header>

        <div
          className={
            zoomed
              ? 'flex-1 overflow-auto overscroll-contain'
              : 'relative flex flex-1 touch-pan-y items-center justify-center overflow-hidden sm:cursor-zoom-in'
          }
          onClick={() => {
            const now = Date.now()
            if (now - lastTap.current < 300) {
              setZoomed((z) => !z)
              lastTap.current = 0
            } else {
              lastTap.current = now
            }
          }}
          onTouchEnd={(e) => {
            const start = touchStart.current
            touchStart.current = null
            if (!start || zoomed) return
            const dx = e.changedTouches[0].clientX - start.x
            const dy = e.changedTouches[0].clientY - start.y
            if (Math.abs(dx) > 60 && Math.abs(dx) > Math.abs(dy)) go(dx > 0 ? index - 1 : index + 1)
            else if (dy > 120 && Math.abs(dy) > Math.abs(dx)) onClose()
          }}
          onTouchStart={(e) => {
            touchStart.current = { x: e.touches[0].clientX, y: e.touches[0].clientY }
          }}
        >
          {screen || placeholder ? (
            <img
              alt={name ? `Photo from ${name}` : 'Photo'}
              className={
                zoomed
                  ? 'h-auto w-[220%] max-w-none'
                  : 'max-h-full max-w-full object-contain select-none'
              }
              draggable={false}
              key={photo.id}
              src={screen?.url ?? placeholder ?? undefined}
            />
          ) : null}
          {!screen && !error ? (
            <span className="absolute inset-0 flex items-center justify-center">
              <span className="rounded-full bg-black/40 p-3">
                <Spinner className="size-6 text-white" />
              </span>
            </span>
          ) : null}
          {error ? (
            <p className="absolute inset-x-8 top-1/2 -translate-y-1/2 rounded-xl bg-black/60 p-4 text-center text-sm">
              This photo couldn&apos;t be loaded. Check your connection and try again.
            </p>
          ) : null}
          {index > 0 ? (
            <NavButton label="Previous photo" onClick={() => go(index - 1)} side="left" />
          ) : null}
          {index < photos.length - 1 ? (
            <NavButton label="Next photo" onClick={() => go(index + 1)} side="right" />
          ) : null}
        </div>

        <footer className="pb-safe bg-gradient-to-t from-black/90 to-black/50 px-4 pt-3 sm:flex sm:items-center sm:gap-6 sm:px-8 sm:pb-2">
          <div className="min-w-0 sm:flex-1">
            {name ? <p className="truncate text-sm font-semibold">{name}</p> : null}
            <p className="text-xs text-white/60">
              {TAKEN.format(new Date(photo.taken_at ?? photo.created_at))}
            </p>
          </div>
          <div
            className={`mt-3 grid gap-2 pb-3 sm:mt-0 sm:flex sm:pb-0 ${canShare ? 'grid-cols-2' : 'grid-cols-1'}`}
          >
            {canShare ? (
              <ViewerAction disabled={!loaded} label="Share" onClick={() => void share()}>
                <Share className="size-4" />
              </ViewerAction>
            ) : null}
            <ViewerAction
              disabled={saving || (!loaded && !medium)}
              label="Download"
              onClick={() => void download()}
            >
              <Download className="size-4" />
            </ViewerAction>
          </div>
          {notice ? (
            <p aria-live="polite" className="pb-3 text-center text-xs text-white/70">
              {notice}
            </p>
          ) : null}
        </footer>
      </div>
    </Portal>
  )
}

function NavButton({
  label,
  onClick,
  side,
}: {
  label: string
  onClick: () => void
  side: 'left' | 'right'
}) {
  const Icon = side === 'left' ? ChevronLeft : ChevronRight
  return (
    <button
      aria-label={label}
      className={`absolute top-1/2 hidden -translate-y-1/2 rounded-full bg-white/10 p-2 backdrop-blur transition-colors hover:bg-white/20 sm:block ${side === 'left' ? 'left-3' : 'right-3'}`}
      onClick={(e) => {
        e.stopPropagation()
        onClick()
      }}
      type="button"
    >
      <Icon className="size-6" />
    </button>
  )
}

function ViewerAction({
  children,
  disabled,
  label,
  onClick,
}: {
  children: React.ReactNode
  disabled: boolean
  label: string
  onClick: () => void
}) {
  return (
    <button
      className="inline-flex h-11 items-center justify-center gap-2 rounded-xl bg-white/10 px-3.5 text-sm font-medium backdrop-blur transition-colors hover:bg-white/20 disabled:opacity-40"
      disabled={disabled}
      onClick={onClick}
      type="button"
    >
      {children}
      {label}
    </button>
  )
}
