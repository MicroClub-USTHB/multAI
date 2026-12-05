import { useQuery } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { useState } from 'react'

import { BrandLogoFull } from '../../components/brand/BrandLogo'
import { EmptyState } from '../../components/EmptyState'
import { QueryError, Skeleton } from '../../components/ui'
import { Avatar } from '../account/Avatar'
import { PendingApprovalsBanner } from '../approvals/PendingApprovalsBanner'
import { useSession } from '../auth/session'
import { NotificationBell } from '../notifications/NotificationBell'
import { myEventsQuery, splitEvents } from './api'
import { ArchivedEventRow, EventCard } from './EventCards'
import { JoinEventCard } from './JoinEventCard'

/** Home tab (events_screen.dart): join an event, then active and archived events. */
export function HomePage() {
  const { me } = useSession()
  const events = useQuery(myEventsQuery())
  const [justJoined, setJustJoined] = useState<null | string>(null)
  const { active, archived } = splitEvents(events.data ?? [])

  return (
    <div className="px-6">
      <header className="flex items-center justify-between py-5">
        <BrandLogoFull className="h-7 w-auto" />
        <div className="flex items-center gap-2">
          <NotificationBell />
          <Link aria-label="Account" className="rounded-full" to="/account">
            <Avatar className="size-9 text-sm" user={me} />
          </Link>
        </div>
      </header>

      <div className="rise-in space-y-8 pb-6">
        <PendingApprovalsBanner />
        <JoinEventCard onJoined={setJustJoined} />

        {events.isPending ? (
          <section className="space-y-3">
            <Skeleton className="h-5 w-32" />
            <Skeleton className="h-20" />
            <Skeleton className="h-20" />
          </section>
        ) : events.isError ? (
          <QueryError message={events.error.message} onRetry={() => void events.refetch()} />
        ) : events.data.length === 0 ? (
          <EmptyState title="No events yet">
            Join your first event with its code or QR code. Your photos will show up here.
          </EmptyState>
        ) : (
          <>
            <section aria-labelledby="active-events">
              <SectionTitle count={active.length} id="active-events">
                Active events
              </SectionTitle>
              {active.length ? (
                <ul className="space-y-2.5">
                  {active.map((event) => (
                    <li key={event.id}>
                      <EventCard event={event} highlight={event.id === justJoined} />
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-muted-foreground text-sm">No active events.</p>
              )}
            </section>

            {archived.length ? (
              <section aria-labelledby="archived-events">
                <SectionTitle count={archived.length} id="archived-events">
                  Archived events
                </SectionTitle>
                <ul className="bg-card border-border divide-border divide-y overflow-hidden rounded-xl border">
                  {archived.map((event) => (
                    <li key={event.id}>
                      <ArchivedEventRow event={event} />
                    </li>
                  ))}
                </ul>
              </section>
            ) : null}
          </>
        )}
      </div>
    </div>
  )
}

function SectionTitle({ children, count, id }: { children: string; count: number; id: string }) {
  return (
    <div className="mb-3 flex items-center justify-between">
      <h2 className="text-sm font-semibold" id={id}>
        {children}
      </h2>
      <span className="text-muted-foreground text-xs font-medium">{count}</span>
    </div>
  )
}
