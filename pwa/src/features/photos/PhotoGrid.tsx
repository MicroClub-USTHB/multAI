import { ImageOff } from 'lucide-react'
import { useEffect, useRef } from 'react'

import type { Photo } from './api'

import { Spinner } from '../../components/ui'
import { useOnScreen } from '../../lib/useOnScreen'
import { useThumbnail } from './thumbnails'

/** Columns of every photo grid, its loading skeletons included: 3 on a phone, up to 6 on a desktop. */
export const PHOTO_GRID =
  'grid grid-cols-3 gap-1.5 sm:grid-cols-4 lg:grid-cols-5 lg:gap-2 xl:grid-cols-6'

function Tile({ index, onOpen, photo }: { index: number; onOpen: () => void; photo: Photo }) {
  const [ref, onScreen] = useOnScreen<HTMLButtonElement>()
  const { error, url } = useThumbnail(photo.id, onScreen)
  return (
    <button
      aria-label={`Open photo ${index + 1}`}
      className="bg-secondary focus-visible:ring-ring relative aspect-square overflow-hidden rounded-lg outline-none hover:opacity-90 focus-visible:ring-2"
      onClick={onOpen}
      ref={ref}
      type="button"
    >
      {url ? (
        <img
          alt=""
          className="size-full animate-[fade-in_300ms_ease-out] object-cover"
          decoding="async"
          draggable={false}
          src={url}
        />
      ) : error ? (
        <ImageOff className="text-muted-foreground absolute inset-0 m-auto size-5" />
      ) : (
        <span className="bg-muted/60 absolute inset-0 animate-pulse" />
      )}
    </button>
  )
}

/** Square thumbnails (PHOTO_GRID columns), loading the next page near the bottom. */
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
