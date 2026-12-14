import { ImageOff } from 'lucide-react'
import { useState } from 'react'

import { Button, Skeleton } from '@/shared/ui'

import type { LowConfidenceReviewDecision } from '../api'
import type { EventPhoto } from '../types'

import { eventPhotoImageUrl } from '../api'

interface EventPhotoGridProps {
  eventId: string
  photos: EventPhoto[]
  total: number
  needsLookTotal: number
  showingNeedsLook: boolean
  isLoading: boolean
  isFetchingMore: boolean
  hasMore: boolean
  isReviewing: boolean
  canModerate: boolean
  onLoadMore: () => void
  onShowNeedsLook: (show: boolean) => void
  onReview: (photoId: string, decision: LowConfidenceReviewDecision) => void
}

function PhotoTile({
  eventId,
  photo,
  isReviewing,
  canModerate,
  onReview,
}: {
  eventId: string
  photo: EventPhoto
  isReviewing: boolean
  canModerate: boolean
  onReview: (photoId: string, decision: LowConfidenceReviewDecision) => void
}) {
  const [failed, setFailed] = useState(false)

  return (
    <div className="space-y-1.5">
      <div className="bg-muted relative aspect-square overflow-hidden rounded-xl">
        {failed ? (
          <div className="text-muted-foreground flex h-full flex-col items-center justify-center gap-1 text-xs">
            <ImageOff className="size-5" />
            Unavailable
          </div>
        ) : (
          <a
            href={eventPhotoImageUrl(eventId, photo.id)}
            target="_blank"
            rel="noreferrer"
            aria-label="Open the photo full size"
            className="block size-full"
          >
            <img
              src={eventPhotoImageUrl(eventId, photo.id, 'thumb')}
              alt=""
              loading="lazy"
              decoding="async"
              className="size-full object-cover"
              onError={() => setFailed(true)}
            />
          </a>
        )}
        <div className="pointer-events-none absolute inset-x-0 bottom-0 flex items-center justify-between gap-1 bg-gradient-to-t from-black/60 to-transparent px-2 pt-6 pb-1.5 text-[10px] font-medium text-white">
          <span>{photo.status}</span>
          <span>
            {photo.face_count} {photo.face_count === 1 ? 'face' : 'faces'}
          </span>
        </div>
      </div>
      {photo.needs_look && canModerate ? (
        <div className="grid gap-1">
          <Button
            size="sm"
            disabled={isReviewing}
            onClick={() => onReview(photo.id, 'publish')}
          >
            Publish
          </Button>
          <Button
            size="sm"
            variant="outline"
            disabled={isReviewing}
            onClick={() => onReview(photo.id, 'keep_private')}
          >
            Keep private
          </Button>
        </div>
      ) : null}
    </div>
  )
}

export function EventPhotoGrid({
  eventId,
  photos,
  total,
  needsLookTotal,
  showingNeedsLook,
  isLoading,
  isFetchingMore,
  hasMore,
  isReviewing,
  canModerate,
  onLoadMore,
  onShowNeedsLook,
  onReview,
}: EventPhotoGridProps) {
  if (isLoading) {
    return (
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5 xl:grid-cols-6">
        {Array.from({ length: 12 }).map((_, i) => (
          <Skeleton key={i} className="aspect-square rounded-xl" />
        ))}
      </div>
    )
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2">
        <Button
          variant={showingNeedsLook ? 'outline' : 'default'}
          onClick={() => onShowNeedsLook(false)}
        >
          All photos
        </Button>
        <Button
          variant={showingNeedsLook ? 'default' : 'outline'}
          onClick={() => onShowNeedsLook(true)}
        >
          Needs a look ({needsLookTotal})
        </Button>
      </div>

      {photos.length === 0 ? (
        <div className="border-border text-muted-foreground rounded-2xl border border-dashed p-10 text-center text-sm">
          {showingNeedsLook
            ? 'No photos need a look right now.'
            : 'No photos in this event yet. Upload some below, or drop a Drive folder.'}
        </div>
      ) : (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5 xl:grid-cols-6">
          {photos.map((photo) => (
            <PhotoTile
              key={photo.id}
              eventId={eventId}
              photo={photo}
              isReviewing={isReviewing}
              canModerate={canModerate}
              onReview={onReview}
            />
          ))}
        </div>
      )}

      {photos.length > 0 ? (
        <div className="flex items-center justify-between">
          <p className="text-muted-foreground text-sm">
            Showing {photos.length} of {total}
          </p>
          {hasMore ? (
            <Button variant="outline" onClick={onLoadMore} disabled={isFetchingMore}>
              {isFetchingMore ? 'Loading…' : 'Load more'}
            </Button>
          ) : null}
        </div>
      ) : null}
    </div>
  )
}
