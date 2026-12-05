import { useQuery } from '@tanstack/react-query'
import { Link, useParams } from '@tanstack/react-router'
import { ArrowLeft, CalendarDays, Clock } from 'lucide-react'

import { EmptyState } from '../../components/EmptyState'
import { Button, QueryError, Skeleton } from '../../components/ui'
import { eventPhase, formatEventDate, myEventsQuery } from './api'
import { PhaseBadge } from './EventCards'

const JOINED = new Intl.DateTimeFormat('en-US', { day: 'numeric', month: 'short', year: 'numeric' })

/**
 * One event (opened from a card). The member API has no single-event route, so
 * it reads from the joined-events list. Its photos come with the photos part.
 */
export function EventPage() {
  const { eventId } = useParams({ strict: false })
  const events = useQuery(myEventsQuery())
  const event = events.data?.find((e) => e.id === eventId)

  return (
    <div className="px-6 pb-6">
      <div className="py-4">
        <Link
          className="text-muted-foreground -ml-2 inline-flex items-center gap-1.5 rounded-md px-2 py-1.5 text-sm font-medium"
          to="/events"
        >
          <ArrowLeft className="size-4" />
          Events
        </Link>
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
          <PhaseBadge phase={eventPhase(event)} />
          <h1 className="mt-3 text-[1.75rem] leading-tight font-semibold tracking-[-0.03em]">
            {event.name}
          </h1>
          <dl className="text-muted-foreground mt-3 space-y-1.5 text-sm">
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

          <div className="bg-card border-border mt-6 rounded-2xl border">
            <EmptyState title="Your photos will land here">
              Once the team uploads this event&apos;s photos, the ones you&apos;re in will show up
              here.
            </EmptyState>
          </div>
        </div>
      )}
    </div>
  )
}
