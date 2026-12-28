import { ImageOff } from 'lucide-react'
import { useState } from 'react'

import { eventPhotoImageUrl } from '@/features/multi/event-photos/api'
import { Button } from '@/shared/ui'

import type { PhotoReview, PhotoReviewAction } from '../types'

import { answersSummary, reasonText, requestedBy, requesterName } from '../utils'

interface PhotoReviewCardProps {
  review: PhotoReview
  canModerate: boolean
  onDecide: (review: PhotoReview, action: PhotoReviewAction) => void
}

const formatDate = (value: string) => new Date(value).toLocaleString()

export function PhotoReviewCard({ review, canModerate, onDecide }: PhotoReviewCardProps) {
  const removed = review.status === 'rejected'

  return (
    <article className="border-border flex flex-col overflow-hidden rounded-2xl border">
      <ReviewPhoto review={review} removed={removed} />
      <div className="flex flex-1 flex-col gap-1 p-4">
        <p className="text-muted-foreground truncate text-xs">{review.event_name}</p>
        <p className="text-sm font-medium break-words">{requestedBy(review)}</p>
        <ul className="space-y-1 py-1 text-sm">
          {review.requests.map((request, i) => (
            <li key={i} className="bg-muted rounded-lg px-3 py-2 break-words">
              {review.requests.length > 1 ? (
                <span className="text-muted-foreground block text-xs">
                  {requesterName(request)}
                </span>
              ) : null}
              {reasonText(request)}
            </li>
          ))}
        </ul>
        {review.status === 'pending' ? (
          <p className="text-muted-foreground text-sm">{answersSummary(review)}</p>
        ) : null}
        <p className="text-muted-foreground text-xs">
          {review.reviewed_at
            ? `${removed ? 'Deleted' : 'Kept'} by ${review.reviewed_by_email ?? 'former staff'}, ${formatDate(review.reviewed_at)}`
            : `Requested ${formatDate(review.created_at)}`}
        </p>
        {canModerate && review.status === 'pending' ? (
          <div className="mt-auto grid grid-cols-2 gap-2 pt-3">
            <Button variant="destructive" onClick={() => onDecide(review, 'remove')}>
              Accept & delete
            </Button>
            <Button onClick={() => onDecide(review, 'publish')}>Refuse & publish</Button>
          </div>
        ) : null}
      </div>
    </article>
  )
}

function ReviewPhoto({ review, removed }: { review: PhotoReview; removed: boolean }) {
  const [failed, setFailed] = useState(false)

  if (removed || failed) {
    return (
      <div className="bg-muted text-muted-foreground flex aspect-[4/3] flex-col items-center justify-center gap-1 text-xs">
        <ImageOff className="size-5" />
        {removed ? 'Photo deleted' : 'Unavailable'}
      </div>
    )
  }

  return (
    <a
      href={eventPhotoImageUrl(review.event_id, review.photo_id)}
      target="_blank"
      rel="noreferrer"
      aria-label={`Open the photo from ${review.event_name} full size`}
      className="bg-muted block aspect-[4/3]"
    >
      <img
        src={eventPhotoImageUrl(review.event_id, review.photo_id, 'medium')}
        alt=""
        loading="lazy"
        decoding="async"
        className="size-full object-contain"
        onError={() => setFailed(true)}
      />
    </a>
  )
}
