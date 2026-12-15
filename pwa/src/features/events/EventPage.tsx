import { useInfiniteQuery, useQuery } from '@tanstack/react-query'
import { Link, useParams } from '@tanstack/react-router'
import { Download } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

import { PageHeader } from '../../components/AppShell'
import { EmptyState } from '../../components/EmptyState'
import { Button, QueryError, Skeleton, Spinner } from '../../components/ui'
import { saveBlob } from '../../lib/download'
import { eventCoverTransition, eventTitleTransition, HAS_VIEW_TRANSITIONS } from '../../lib/motion'
import { downloadEventZip } from '../backup/api'
import { countKinds, isKind, type PhotoKind } from '../photos/api'
import { PhotoBrowser } from '../photos/PhotoBrowser'
import { ordered, PhotoFilters, type PhotoOrder } from '../photos/PhotoFilters'
import { PHOTO_GRID } from '../photos/PhotoGrid'
import { eventCoverQuery, eventPhotosQuery } from '../photos/queries'
import { useThumbnail } from '../photos/thumbnails'
import { eventPhase, formatEventDate, myEventsQuery } from './api'
import { PhaseBadge } from './EventCards'

/**
 * Figma ui / event page, one event: back chevron and the event name, a line
 * under it, the cover photo, then the filtered photo grid. The member API has
 * no single-event route, so the event comes from the joined-events list.
 * Events have no description or cover yet (issue #143): the line shows the
 * dates and the cover is the newest photo.
 */
export function EventPage() {
  const { eventId } = useParams({ strict: false })
  const events = useQuery(myEventsQuery())
  const event = events.data?.find((e) => e.id === eventId)

  if (events.isPending) {
    return (
      <div className="space-y-3 px-6 pt-6 md:px-8">
        <Skeleton className="h-9 w-2/3" />
        <Skeleton className="h-4 w-1/2" />
        <Skeleton className="aspect-[2.2/1] w-full rounded-lg" />
      </div>
    )
  }
  if (events.isError) {
    return (
      <div className="px-6 pt-6">
        <QueryError message={events.error.message} onRetry={() => void events.refetch()} />
      </div>
    )
  }
  if (!event) {
    return (
      <>
        <PageHeader back="/events" title="Event" />
        <EmptyState
          action={
            <Link to="/events">
              <Button tabIndex={-1}>Back to events</Button>
            </Link>
          }
          title="You haven’t joined this event, or it no longer exists."
        />
      </>
    )
  }

  return (
    // With view transitions the page change already animates it in.
    <div className={HAS_VIEW_TRANSITIONS ? undefined : 'rise-in'}>
      <PageHeader
        action={
          <>
            <PhaseBadge phase={eventPhase(event)} />
            <DownloadAll eventId={event.id} eventName={event.name} />
          </>
        }
        back="/events"
        subtitle={`Your favorite moments from ${event.name} are here · ${formatEventDate(event)}`}
        title={event.name}
        titleTransitionName={eventTitleTransition(event.id)}
      />
      <div className="px-6 pb-6 md:px-8">
        <Cover eventId={event.id} />
        <EventPhotos eventId={event.id} eventName={event.name} />
      </div>
    </div>
  )
}

/** Figma banner under the title: the event's newest photo, wide and rounded. */
function Cover({ eventId }: { eventId: string }) {
  const cover = useQuery(eventCoverQuery(eventId))
  const thumb = useThumbnail(cover.data?.photoId ?? null, true)
  if (cover.isSuccess && !cover.data.photoId) return null
  return (
    <div
      className="bg-secondary mb-5 aspect-[2.2/1] w-full overflow-hidden rounded-lg md:aspect-[4/1]"
      style={{ viewTransitionName: eventCoverTransition(eventId) }}
    >
      {thumb.url ? (
        <img
          alt=""
          className="size-full animate-[fade-in_400ms_ease-out] object-cover"
          src={thumb.url}
        />
      ) : (
        <div className="shimmer size-full" />
      )}
    </div>
  )
}

/** The event's public photos plus the member's own, with the Figma filters. */
function EventPhotos({ eventId, eventName }: { eventId: string; eventName: string }) {
  const query = useInfiniteQuery(eventPhotosQuery(eventId))
  const [kind, setKind] = useState<PhotoKind>('all')
  const [order, setOrder] = useState<PhotoOrder>('newest')
  const photos = query.data?.pages.flatMap((page) => page.items) ?? []
  const shown = ordered(
    photos.filter((p) => isKind(p, kind)),
    order,
  )

  if (query.isPending) {
    return (
      <div className={PHOTO_GRID}>
        {Array.from({ length: 6 }, (_, i) => (
          <Skeleton className="aspect-[3/2] rounded-sm" key={i} />
        ))}
      </div>
    )
  }
  if (query.isError) {
    return <QueryError message={query.error.message} onRetry={() => void query.refetch()} />
  }
  if (photos.length === 0) return <EmptyState title="No photos to show here yet" />

  return (
    <section aria-label="Photos">
      <PhotoFilters
        counts={countKinds(photos)}
        kind={kind}
        more={query.hasNextPage}
        onKind={setKind}
        onOrder={setOrder}
        order={order}
      />
      {shown.length === 0 && !query.hasNextPage ? (
        <EmptyState title="No photos match this filter" />
      ) : (
        <PhotoBrowser
          eventName={() => eventName}
          fetchNextPage={() => void query.fetchNextPage()}
          hasNextPage={query.hasNextPage}
          isFetchingNextPage={query.isFetchingNextPage}
          photos={shown}
        />
      )}
    </section>
  )
}

/**
 * "Download all": every photo of the event the member can see, as one zip
 * (name of the event). A ring shows the progress; tap again to cancel.
 */
function DownloadAll({ eventId, eventName }: { eventId: string; eventName: string }) {
  const [progress, setProgress] = useState<null | number | undefined>(undefined)
  const [error, setError] = useState<null | string>(null)
  const abort = useRef<AbortController | null>(null)
  const busy = progress !== undefined

  useEffect(() => () => abort.current?.abort(), [])

  const start = async () => {
    if (busy) {
      abort.current?.abort()
      setProgress(undefined)
      return
    }
    setError(null)
    abort.current = new AbortController()
    setProgress(null)
    try {
      const { blob } = await downloadEventZip(eventId, setProgress, abort.current.signal)
      saveBlob(blob, `${eventName.replace(/[^\w\- ]+/g, '').trim() || 'Event'}.zip`)
    } catch (e) {
      if ((e as Error).name !== 'AbortError') setError((e as Error).message)
    } finally {
      setProgress(undefined)
    }
  }

  const pct = typeof progress === 'number' ? progress : 0
  return (
    <div className="relative">
      <button
        aria-label={busy ? 'Cancel the download' : 'Download all photos of this event'}
        className="bg-muted border-border text-primary hover:bg-secondary relative flex size-10 items-center justify-center rounded-full border transition-colors"
        onClick={() => void start()}
        title={busy ? 'Cancel' : 'Download all'}
        type="button"
      >
        {busy ? (
          progress === null ? (
            <Spinner className="size-5" />
          ) : (
            <svg aria-hidden className="size-7 -rotate-90" viewBox="0 0 36 36">
              <circle
                className="stroke-secondary"
                cx="18"
                cy="18"
                fill="none"
                r="15"
                strokeWidth="3"
              />
              <circle
                className="stroke-primary transition-[stroke-dashoffset] duration-200"
                cx="18"
                cy="18"
                fill="none"
                r="15"
                strokeDasharray={94.25}
                strokeDashoffset={94.25 * (1 - pct)}
                strokeLinecap="round"
                strokeWidth="3"
              />
            </svg>
          )
        ) : (
          <Download className="size-5" />
        )}
      </button>
      {error ? (
        <p
          className="bg-card border-destructive/20 text-destructive absolute top-full right-0 z-20 mt-2 w-56 rounded-md border p-2 text-xs shadow-md"
          role="alert"
        >
          {error}
        </p>
      ) : null}
    </div>
  )
}
