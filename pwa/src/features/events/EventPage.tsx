import { useInfiniteQuery, useQuery } from '@tanstack/react-query'
import { Link, useParams } from '@tanstack/react-router'
import { useState } from 'react'

import { PageHeader } from '../../components/AppShell'
import { EmptyState } from '../../components/EmptyState'
import { Button, QueryError, Skeleton } from '../../components/ui'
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
    <div className="rise-in">
      <PageHeader
        action={<PhaseBadge phase={eventPhase(event)} />}
        back="/events"
        subtitle={`Your favorite moments from ${event.name} are here · ${formatEventDate(event)}`}
        title={event.name}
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
    <div className="bg-secondary mb-5 aspect-[2.2/1] w-full overflow-hidden rounded-lg md:aspect-[4/1]">
      {thumb.url ? (
        <img
          alt=""
          className="size-full animate-[fade-in_400ms_ease-out] object-cover"
          src={thumb.url}
        />
      ) : (
        <div className="size-full animate-pulse" />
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
