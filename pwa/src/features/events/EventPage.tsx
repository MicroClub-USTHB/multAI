import { useInfiniteQuery, useQuery } from '@tanstack/react-query'
import { Link, useParams } from '@tanstack/react-router'
import { CalendarDays, Clock } from 'lucide-react'

import { PageBanner } from '../../components/AppShell'
import { BackButton } from '../../components/BackButton'
import { EmptyState } from '../../components/EmptyState'
import { Button, QueryError, Skeleton } from '../../components/ui'
import { PhotoBrowser } from '../photos/PhotoBrowser'
import { PHOTO_GRID } from '../photos/PhotoGrid'
import { eventPhotosQuery } from '../photos/queries'
import { eventPhase, formatEventDate, myEventsQuery } from './api'
import { PhaseBadge } from './EventCards'

const JOINED = new Intl.DateTimeFormat('en-US', { day: 'numeric', month: 'short', year: 'numeric' })

/**
 * One event (event_photos_screen.dart). The member API has no single-event
 * route, so the event is read from the joined-events list.
 */
export function EventPage() {
  const { eventId } = useParams({ strict: false })
  const events = useQuery(myEventsQuery())
  const event = events.data?.find((e) => e.id === eventId)

  return (
    <div className="px-6 pb-6 md:pt-6">
      <div className="md:hidden">
        <BackButton fallback="/events" label="Events" />
      </div>

      {events.isPending ? (
        <div className="space-y-3">
          <Skeleton className="h-8 w-2/3" />
          <Skeleton className="h-4 w-1/3" />
        </div>
      ) : events.isError ? (
        <QueryError message={events.error.message} onRetry={() => void events.refetch()} />
      ) : !event ? (
        <EmptyState
          action={
            <Link to="/events">
              <Button tabIndex={-1} variant="outline">
                Back to events
              </Button>
            </Link>
          }
          title="Event not found"
        >
          You haven&apos;t joined this event, or it no longer exists.
        </EmptyState>
      ) : (
        <div className="rise-in">
          <PageBanner
            description={`${formatEventDate(event)} · Joined ${JOINED.format(new Date(event.joined_at))}`}
            eyebrow={
              <span className="inline-flex rounded-full bg-black/30">
                <PhaseBadge phase={eventPhase(event)} />
              </span>
            }
            title={event.name}
          />
          <div className="md:hidden">
            <PhaseBadge phase={eventPhase(event)} />
          </div>
          <h1 className="mt-3 text-[1.75rem] leading-tight font-semibold tracking-[-0.03em] md:hidden">
            {event.name}
          </h1>
          <dl className="text-muted-foreground mt-3 space-y-1.5 text-sm md:hidden">
            <div className="flex items-center gap-2">
              <CalendarDays className="size-4" />
              <dt className="sr-only">Date</dt>
              <dd>{formatEventDate(event)}</dd>
            </div>
            <div className="flex items-center gap-2">
              <Clock className="size-4" />
              <dt className="sr-only">Joined</dt>
              <dd>Joined {JOINED.format(new Date(event.joined_at))}</dd>
            </div>
          </dl>

          <EventPhotos eventId={event.id} eventName={event.name} />
        </div>
      )}
    </div>
  )
}

/** The event's public photos plus the member's own. */
function EventPhotos({ eventId, eventName }: { eventId: string; eventName: string }) {
  const query = useInfiniteQuery(eventPhotosQuery(eventId))
  const photos = query.data?.pages.flatMap((page) => page.items) ?? []
  const total = query.data?.pages[0]?.total ?? 0

  return (
    <section aria-labelledby="event-photos" className="mt-7">
      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-sm font-semibold" id="event-photos">
          Photos
        </h2>
        {query.isSuccess ? (
          <span className="text-muted-foreground text-xs font-medium tabular-nums">{total}</span>
        ) : null}
      </div>
      {query.isPending ? (
        <div className={PHOTO_GRID}>
          {Array.from({ length: 6 }, (_, i) => (
            <Skeleton className="aspect-square rounded-lg" key={i} />
          ))}
        </div>
      ) : query.isError ? (
        <QueryError message={query.error.message} onRetry={() => void query.refetch()} />
      ) : photos.length === 0 ? (
        <div className="bg-card border-border rounded-2xl border">
          <EmptyState title="No photos yet">
            Once the team uploads this event&apos;s photos, the ones you&apos;re in will show up
            here.
          </EmptyState>
        </div>
      ) : (
        <PhotoBrowser
          eventName={() => eventName}
          fetchNextPage={() => void query.fetchNextPage()}
          hasNextPage={query.hasNextPage}
          isFetchingNextPage={query.isFetchingNextPage}
          photos={photos}
        />
      )}
    </section>
  )
}
