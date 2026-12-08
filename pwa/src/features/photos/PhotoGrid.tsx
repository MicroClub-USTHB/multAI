import { clsx } from 'clsx'
import { Download, Ellipsis, ImageOff, Maximize2, Share } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

import type { Photo } from './api'

import { Spinner } from '../../components/ui'
import { savePhoto, sharePhoto } from '../../lib/download'
import { useOnScreen } from '../../lib/useOnScreen'
import { useThumbnail } from './thumbnails'

/** Figma photo grid: 2 columns on a phone, up to 5 on a desktop. */
export const PHOTO_GRID =
  'grid grid-cols-2 gap-x-2 gap-y-1 sm:grid-cols-3 lg:grid-cols-4 lg:gap-x-3 xl:grid-cols-5'

/** Figma tile: a 3:2 photo with small corners, and a "…" menu under its right edge. */
function Tile({ index, onOpen, photo }: { index: number; onOpen: () => void; photo: Photo }) {
  const [ref, onScreen] = useOnScreen<HTMLButtonElement>()
  const { error, url } = useThumbnail(photo.id, onScreen)
  return (
    <div className="group">
      <button
        aria-label={`Open photo ${index + 1}`}
        className="bg-secondary focus-visible:ring-ring relative block aspect-[3/2] w-full overflow-hidden rounded-sm outline-none focus-visible:ring-4"
        onClick={onOpen}
        ref={ref}
        type="button"
      >
        {url ? (
          <img
            alt=""
            className="size-full animate-[fade-in_300ms_ease-out] object-cover transition-transform duration-500 ease-out group-hover:scale-[1.04]"
            decoding="async"
            draggable={false}
            src={url}
          />
        ) : error ? (
          <ImageOff className="text-muted-foreground absolute inset-0 m-auto size-5" />
        ) : (
          <span className="bg-muted absolute inset-0 animate-pulse" />
        )}
      </button>
      <div className="flex justify-end">
        <PhotoMenu onOpen={onOpen} photo={photo} />
      </div>
    </div>
  )
}

function PhotoMenu({ onOpen, photo }: { onOpen: () => void; photo: Photo }) {
  const [open, setOpen] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<null | string>(null)
  const box = useRef<HTMLDivElement>(null)
  const canShare = typeof navigator !== 'undefined' && 'share' in navigator

  useEffect(() => {
    if (!open) return
    const onPointer = (e: PointerEvent) =>
      !box.current?.contains(e.target as Node) && setOpen(false)
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false)
    document.addEventListener('pointerdown', onPointer)
    window.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('pointerdown', onPointer)
      window.removeEventListener('keydown', onKey)
    }
  }, [open])

  const run = async (action: () => Promise<unknown>) => {
    setBusy(true)
    setError(null)
    try {
      await action()
      setOpen(false)
    } catch (err) {
      if (!(err instanceof DOMException && err.name === 'AbortError')) {
        setError(err instanceof Error ? err.message : 'Something went wrong.')
      }
    } finally {
      setBusy(false)
    }
  }

  const item =
    'text-foreground hover:bg-muted flex w-full items-center gap-2 rounded-md px-2.5 py-2 text-left text-sm disabled:opacity-50'

  return (
    <div className="relative" ref={box}>
      <button
        aria-expanded={open}
        aria-haspopup="menu"
        aria-label="Photo options"
        className="text-foreground hover:bg-muted -mr-1 flex h-5 items-center rounded px-1"
        onClick={() => setOpen((v) => !v)}
        type="button"
      >
        {busy ? <Spinner className="size-3.5" /> : <Ellipsis className="size-4" />}
      </button>
      {open ? (
        <div
          className="bg-card border-border absolute top-full right-0 z-30 mt-1 w-44 animate-[dialog-in_160ms_ease-out] rounded-lg border p-1 shadow-md"
          role="menu"
        >
          <button
            className={item}
            onClick={() => (setOpen(false), onOpen())}
            role="menuitem"
            type="button"
          >
            <Maximize2 className="size-4" />
            Open
          </button>
          <button
            className={item}
            disabled={busy}
            onClick={() => void run(() => savePhoto(photo))}
            role="menuitem"
            type="button"
          >
            <Download className="size-4" />
            Download
          </button>
          {canShare ? (
            <button
              className={item}
              disabled={busy}
              onClick={() => void run(() => sharePhoto(photo))}
              role="menuitem"
              type="button"
            >
              <Share className="size-4" />
              Share
            </button>
          ) : null}
          {error ? <p className={clsx('text-destructive px-2.5 py-1.5 text-xs')}>{error}</p> : null}
        </div>
      ) : null}
    </div>
  )
}

/** Photo tiles in PHOTO_GRID columns, loading the next page near the bottom. */
export function PhotoGrid({
  hasMore,
  loadingMore,
  onLoadMore,
  onOpen,
  photos,
}: {
  hasMore: boolean
  loadingMore: boolean
  onLoadMore: () => void
  onOpen: (index: number) => void
  photos: Photo[]
}) {
  const sentinel = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const node = sentinel.current
    if (!node || !hasMore || loadingMore) return
    const observer = new IntersectionObserver(
      (entries) => entries.some((e) => e.isIntersecting) && onLoadMore(),
      { rootMargin: '800px 0px' },
    )
    observer.observe(node)
    return () => observer.disconnect()
  }, [hasMore, loadingMore, onLoadMore])

  return (
    <>
      <ul className={PHOTO_GRID}>
        {photos.map((photo, index) => (
          <li key={photo.id}>
            <Tile index={index} onOpen={() => onOpen(index)} photo={photo} />
          </li>
        ))}
      </ul>
      {hasMore ? (
        <div className="text-muted-foreground flex h-16 items-center justify-center" ref={sentinel}>
          {loadingMore ? <Spinner className="size-5" /> : null}
        </div>
      ) : null}
    </>
  )
}
