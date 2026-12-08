import { useQuery } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'

import { PageHeader } from '../../components/AppShell'
import { EmptyState } from '../../components/EmptyState'
import { Button, QueryError, Skeleton } from '../../components/ui'
import { myEventsQuery, splitEvents } from './api'
import { EventTile } from './EventCards'

const EVENT_GRID =
  'grid grid-cols-2 gap-x-3 gap-y-4 sm:grid-cols-3 lg:grid-cols-4 lg:gap-x-4 lg:gap-y-6 xl:grid-cols-5'

/** Events tab (event_grid_screen.dart): every joined event as a grid. */
export function EventsPage() {
  const events = useQuery(myEventsQuery())
  const split = splitEvents(events.data ?? [])
  const all = [...split.active, ...split.archived]

  return (
    <>
      <PageHeader
        subtitle={events.data ? `${events.data.length} joined` : undefined}
        title="Your events"
      />
      <div className="px-6 pb-6">
        {events.isPending ? (
          <div className={EVENT_GRID}>
            {[0, 1, 2, 3].map((i) => (
              <Skeleton className="aspect-[4/5]" key={i} />
            ))}
          </div>
        ) : events.isError ? (
          <QueryError message={events.error.message} onRetry={() => void events.refetch()} />
        ) : all.length === 0 ? (
          <EmptyState
            action={
              <Link to="/">
                <Button tabIndex={-1}>Join an event</Button>
              </Link>
            }
            title="No events yet"
          >
            Events you join appear here.
          </EmptyState>
        ) : (
          <ul className={`rise-in ${EVENT_GRID}`}>
            {all.map((event) => (
              <li key={event.id}>
                <EventTile event={event} />
              </li>
            ))}
          </ul>
        )}
      </div>
    </>
  )
}
