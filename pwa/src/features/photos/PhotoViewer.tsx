import { ChevronLeft, ChevronRight, Download, Share, X } from 'lucide-react'
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'

import { Portal } from '../../components/Portal'
import { Spinner } from '../../components/ui'
import { IS_IOS, saveBlob } from '../../lib/download'
import { coverFrom, EASE_DRAWER, EASE_OUT, onScreen, prefersReducedMotion } from '../../lib/motion'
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

/** The grid tile a photo was opened from, if it is still on screen. */
function tileOf(photoId: string): HTMLElement | null {
  const tile = document.querySelector<HTMLElement>(`[data-photo-tile="${CSS.escape(photoId)}"]`)
  return tile && onScreen(tile.getBoundingClientRect()) ? tile : null
}

/**
 * The viewer's motion: the photo grows out of its tile on open, follows the
 * finger on a swipe down, and shrinks back into its tile on close. Without a
 * tile on screen (approvals, or scrolled away) it fades instead. While open,
 * the tile itself is hidden, so the photo looks lifted out of the grid.
 */
function useViewerMotion(photoId: string | undefined, onClose: () => void) {
  const image = useRef<HTMLImageElement>(null)
  const backdrop = useRef<HTMLDivElement>(null)
  const chrome = useRef<HTMLElement[]>([])
  const opened = useRef(false)
  const closing = useRef(false)
  const reduced = useRef(prefersReducedMotion())

  // Hide the tile of the photo on screen; show it again when leaving it.
  useEffect(() => {
    if (!photoId) return
    const tile = document.querySelector<HTMLElement>(`[data-photo-tile="${CSS.escape(photoId)}"]`)
    if (tile) tile.style.visibility = 'hidden'
    return () => {
      if (tile) tile.style.visibility = ''
    }
  }, [photoId])

  /** Runs once, when the first picture of the photo is on screen. */
  const playOpen = useCallback(() => {
    const img = image.current
    if (opened.current || !img || !photoId) return
    opened.current = true
    const tile = reduced.current ? null : tileOf(photoId)
    const backdropIn = { duration: reduced.current ? 150 : 260, easing: EASE_OUT }
    backdrop.current?.animate([{ opacity: 0 }, { opacity: 1 }], backdropIn)
    chrome.current.forEach((el) =>
      el.animate([{ opacity: 0 }, { opacity: 1 }], { ...backdropIn, delay: 80, fill: 'backwards' }),
    )
    if (!tile) {
      img.animate(
        [
          { opacity: 0, transform: 'scale(0.96)' },
          { opacity: 1, transform: 'none' },
        ],
        {
          duration: reduced.current ? 150 : 240,
          easing: EASE_OUT,
        },
      )
      return
    }
    const from = coverFrom(tile.getBoundingClientRect(), img.getBoundingClientRect())
    img.animate([from, { clipPath: 'inset(0px 0px round 0px)', transform: 'none' }], {
      duration: 360,
      easing: EASE_DRAWER,
    })
  }, [photoId])

  /** Close with the photo going home to its tile, from wherever it is now. */
  const close = useCallback(() => {
    const img = image.current
    if (closing.current) return
    closing.current = true
    const tile = photoId && !reduced.current ? tileOf(photoId) : null
    const duration = reduced.current ? 120 : 280
    for (const el of [backdrop.current, ...chrome.current]) {
      el?.animate([{ opacity: getComputedStyle(el).opacity }, { opacity: 0 }], {
        duration,
        easing: EASE_OUT,
        fill: 'forwards',
      })
    }
    if (!img) return onClose()
    const current = img.style.transform || 'none'
    img.style.transform = ''
    let move: Animation
    if (tile) {
      // Measure without the drag offset: coverFrom works from the resting box.
      const to = coverFrom(tile.getBoundingClientRect(), img.getBoundingClientRect())
      move = img.animate([{ clipPath: 'inset(0px 0px round 0px)', transform: current }, to], {
        duration,
        easing: EASE_DRAWER,
        fill: 'forwards',
      })
    } else {
      move = img.animate(
        [
          { opacity: 1, transform: current },
          { opacity: 0, transform: `${current === 'none' ? '' : current} scale(0.92)`.trim() },
        ],
        { duration, easing: EASE_OUT, fill: 'forwards' },
      )
    }
    move.onfinish = onClose
    move.oncancel = onClose
  }, [onClose, photoId])

  // A picture already decoded (the cached thumbnail) fires no load event to wait for.
  useLayoutEffect(() => {
    if (image.current?.complete && image.current.naturalWidth) playOpen()
  })

  /** Swipe down: the photo follows the finger and the black behind it thins. */
  const drag = useCallback((dy: number) => {
    const img = image.current
    if (!img || closing.current) return
    const pull = Math.max(0, dy)
    const progress = Math.min(pull / (window.innerHeight * 0.6), 1)
    img.style.transform = `translateY(${pull}px) scale(${1 - progress * 0.25})`
    if (backdrop.current) backdrop.current.style.opacity = String(1 - progress * 0.85)
    chrome.current.forEach((el) => (el.style.opacity = String(1 - progress * 2)))
  }, [])

  /** Let go: far or fast enough closes, otherwise the photo settles back. */
  const release = useCallback(
    (dy: number, msElapsed: number) => {
      const img = image.current
      if (!img || closing.current) return
      const velocity = dy / Math.max(msElapsed, 1)
      if (dy > 120 || (dy > 30 && velocity > 0.5)) {
        // The backdrop and bars fade on from where the drag left them.
        return close()
      }
      const current = img.style.transform
      img.style.transform = ''
      img.animate([{ transform: current || 'none' }, { transform: 'none' }], {
        duration: 260,
        easing: EASE_DRAWER,
      })
      for (const el of [backdrop.current, ...chrome.current]) {
        if (!el) continue
        const from = el.style.opacity
        el.style.opacity = ''
        el.animate([{ opacity: from || '1' }, { opacity: 1 }], { duration: 200, easing: EASE_OUT })
      }
    },
    [close],
  )

  const setChrome = (index: number) => (el: HTMLElement | null) => {
    if (el) chrome.current[index] = el
  }

  return { backdrop, close, drag, image, playOpen, release, setChrome }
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
  const touchStart = useRef<null | { at: number; vertical: boolean | null; x: number; y: number }>(
    null,
  )
  const motion = useViewerMotion(photo?.id, onClose)
  const close = motion.close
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
      if (event.key === 'Escape') close()
      if (event.key === 'ArrowLeft') go(index - 1)
      if (event.key === 'ArrowRight') go(index + 1)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [close, go, index])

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
        className="fixed inset-0 z-50 flex flex-col text-white"
        role="dialog"
      >
        <div aria-hidden className="absolute inset-0 bg-black" ref={motion.backdrop} />
        <header
          ref={motion.setChrome(0)}
          className="pt-safe absolute inset-x-0 top-0 z-10 flex items-center justify-between bg-gradient-to-b from-black/70 to-transparent px-2 pb-6"
        >
          <button
            aria-label="Close"
            className="rounded-full p-3 transition-colors hover:bg-white/10"
            onClick={close}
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
              ? 'relative flex-1 overflow-auto overscroll-contain'
              : // touch-none: a swipe down drags the photo instead of the page.
                'relative flex flex-1 touch-none items-center justify-center overflow-hidden sm:cursor-zoom-in'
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
            if (start.vertical) motion.release(dy, Date.now() - start.at)
            else if (Math.abs(dx) > 60 && Math.abs(dx) > Math.abs(dy))
              go(dx > 0 ? index - 1 : index + 1)
          }}
          onTouchMove={(e) => {
            const start = touchStart.current
            // One finger only: a second one would make the photo jump.
            if (!start || zoomed || e.touches.length > 1) return
            const dx = e.touches[0].clientX - start.x
            const dy = e.touches[0].clientY - start.y
            // Decide the direction once, after a few pixels.
            if (start.vertical === null && Math.hypot(dx, dy) > 8)
              start.vertical = dy > 0 && Math.abs(dy) > Math.abs(dx)
            if (start.vertical) motion.drag(dy)
          }}
          onTouchStart={(e) => {
            if (e.touches.length > 1) return
            touchStart.current = {
              at: Date.now(),
              vertical: null,
              x: e.touches[0].clientX,
              y: e.touches[0].clientY,
            }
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
              onLoad={motion.playOpen}
              ref={motion.image}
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

        <footer
          ref={motion.setChrome(1)}
          className="pb-safe relative bg-gradient-to-t from-black/90 to-black/50 px-4 pt-3 sm:flex sm:items-center sm:gap-6 sm:px-8 sm:pb-2"
        >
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
