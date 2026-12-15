import { Link } from '@tanstack/react-router'
import { ChevronRight } from 'lucide-react'
import { type CSSProperties, useEffect } from 'react'

import { Mascot } from '../../components/brand/Mascot'
import { markPhotosSeen } from '../../lib/prefs'
import { useNewPhotos } from './newPhotos'
import { useThumbnail } from './thumbnails'

/**
 * Home's "you're in new photos" moment: the mascot hops for joy and up to
 * three of the new photos fan out next to it. Tapping opens the gallery,
 * where they carry a "New" badge.
 */
export function NewPhotosBanner() {
  const { fresh, newest, seenAt } = useNewPhotos()

  // First visit: start counting from now, without a celebration.
  useEffect(() => {
    if (!seenAt && newest) markPhotosSeen(newest)
  }, [newest, seenAt])

  if (!fresh.length) return null
  const count = fresh.length
  return (
    <Link
      className="border-primary/20 bg-card press mt-3 flex items-center gap-3 rounded-xl border p-3 shadow-sm first:mt-0"
      to="/gallery"
    >
      <Mascot className="mascot-cheer size-11 shrink-0" float={false} />
      <span className="min-w-0 flex-1">
        <span className="text-primary block text-sm font-semibold">
          You&apos;re in {count} new photo{count === 1 ? '' : 's'}!
        </span>
        <span className="text-muted-foreground block text-xs">
          Tap to see them in your gallery.
        </span>
      </span>
      <span className="relative mr-1 h-10 w-14 shrink-0">
        {fresh.slice(0, 3).map((photo, i, shown) => (
          <FannedPhoto
            i={i}
            key={photo.id}
            photoId={photo.id}
            // Spread around the middle one: -9°, 0°, 9°.
            rotate={(i - (shown.length - 1) / 2) * 9}
          />
        ))}
      </span>
      <ChevronRight className="text-primary size-4 shrink-0" />
    </Link>
  )
}

function FannedPhoto({ i, photoId, rotate }: { i: number; photoId: string; rotate: number }) {
  const { url } = useThumbnail(photoId, true)
  return (
    <span
      className="bg-secondary fan-in absolute inset-y-0 left-2 w-10 overflow-hidden rounded-md border-2 border-white shadow-md"
      style={
        { '--i': i, rotate: `${rotate}deg`, translate: `${rotate * 0.6}px 0` } as CSSProperties
      }
    >
      {url ? <img alt="" className="size-full object-cover" src={url} /> : null}
    </span>
  )
}
