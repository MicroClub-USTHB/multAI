import { Link } from '@tanstack/react-router'
import { ImageOff } from 'lucide-react'
import { useState } from 'react'

import { eventPhotoImageUrl } from '@/features/multi/event-photos/api'
import { Button } from '@/shared/ui'

import type { PhotoFailure, PhotoFailureAction } from '../types'

interface PhotoFailureCardProps {
  failure: PhotoFailure
  onDecide: (failure: PhotoFailure, action: PhotoFailureAction) => void
}

export function PhotoFailureCard({ failure, onDecide }: PhotoFailureCardProps) {
  return (
    <article className="border-border flex flex-col overflow-hidden rounded-2xl border">
      <FailedPhoto failure={failure} />
      <div className="flex flex-1 flex-col gap-1 p-4">
        <Link
          to="/multi/events/$eventId"
          params={{ eventId: failure.event_id }}
          className="text-muted-foreground truncate text-xs underline-offset-2 hover:underline"
        >
          {failure.event_name}
        </Link>
        <p className="text-sm font-medium">
          Failed after {failure.attempts} attempts
        </p>
        <p className="bg-muted rounded-lg px-3 py-2 font-mono text-xs break-words">
          {failure.error}
        </p>
        <p className="text-muted-foreground text-xs">
          {new Date(failure.created_at).toLocaleString()}
        </p>
        <div className="mt-auto grid grid-cols-2 gap-2 pt-3">
          <Button variant="destructive" onClick={() => onDecide(failure, 'remove')}>
            Remove photo
          </Button>
          <Button onClick={() => onDecide(failure, 'retry')}>Retry</Button>
        </div>
      </div>
    </article>
  )
}

function FailedPhoto({ failure }: { failure: PhotoFailure }) {
  const [failed, setFailed] = useState(false)

  if (failed) {
    return (
      <div className="bg-muted text-muted-foreground flex aspect-[4/3] flex-col items-center justify-center gap-1 text-xs">
        <ImageOff className="size-5" />
        Unavailable
      </div>
    )
  }

  return (
    <a
      href={eventPhotoImageUrl(failure.event_id, failure.photo_id)}
      target="_blank"
      rel="noreferrer"
      aria-label={`Open the photo from ${failure.event_name} full size`}
      className="bg-muted block aspect-[4/3]"
    >
      <img
        src={eventPhotoImageUrl(failure.event_id, failure.photo_id, 'medium')}
        alt=""
        loading="lazy"
        decoding="async"
        className="size-full object-contain"
        onError={() => setFailed(true)}
      />
    </a>
  )
}
