import { useQuery } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { CalendarDays, Images, Radio, ShieldCheck } from 'lucide-react'
import { useState } from 'react'

import { PageBanner } from '../../components/AppShell'
import { BrandLogoFull } from '../../components/brand/BrandLogo'
import { EmptyState } from '../../components/EmptyState'
import { StatsCard } from '../../components/StatsCard'
import { Button, QueryError, Skeleton } from '../../components/ui'
import { Avatar } from '../account/Avatar'
import { approvalsQuery } from '../approvals/api'
import { PendingApprovalsBanner } from '../approvals/PendingApprovalsBanner'
import { useSession } from '../auth/session'
import { NotificationBell } from '../notifications/NotificationBell'
import { eventPhase, myEventsQuery, splitEvents } from './api'
import { ArchivedEventRow, EventCard } from './EventCards'
import { JoinEventCard } from './JoinEventCard'

/** Home tab (events_screen.dart): join an event, then active and archived events. */
export function HomePage() {
  const { me } = useSession()
  const events = useQuery(myEventsQuery())
  const pending = useQuery(approvalsQuery('pending'))
  const [justJoined, setJustJoined] = useState<null | string>(null)
  const { active, archived } = splitEvents(events.data ?? [])

  return (
    <div className="px-6">
      {/* Phones: logo, bell and avatar. Wider screens have them in the sidebar. */}
      <header className="flex items-center justify-between py-5 md:hidden">
        <BrandLogoFull className="h-7 w-auto" />
        <div className="flex items-center gap-2">
          <NotificationBell />
          <Link aria-label="Account" className="rounded-full" to="/account">
            <Avatar className="size-9 text-sm" user={me} />
          </Link>
        </div>
      </header>
      <div className="hidden space-y-6 pt-6 pb-8 md:block">
        <PageBanner
          actions={
            <Link to="/gallery">
              <Button className="bg-paper text-navy hover:bg-white" tabIndex={-1}>
                <Images className="size-4" />
                Open your gallery
              </Button>
            </Link>
          }
          description="Your Micro Club events and every photo you're in, found for you."
          title={me?.name ? `Welcome back, ${me.name.split(' ')[0]}` : 'Welcome back'}
        />
        <div className="grid grid-cols-3 gap-4">
          <StatsCard
            icon={CalendarDays}
            title="Events joined"
            tone="lavender"
            value={events.data ? events.data.length : null}
          />
          <StatsCard
            icon={Radio}
            title="Live or upcoming"
            tone="periwinkle"
            value={
              events.data
                ? events.data.filter((e) => ['live', 'upcoming'].includes(eventPhase(e))).length
                : null
            }
          />
          <StatsCard
            icon={ShieldCheck}
            title="Photos waiting for your OK"
            tone="indigo"
            value={pending.data ? pending.data.length : null}
          />
        </div>
      </div>

      <div className="rise-in grid gap-8 pb-6 lg:grid-cols-[minmax(0,1fr)_22rem] lg:items-start">
        <aside className="space-y-8 lg:sticky lg:top-6 lg:order-last">
          <PendingApprovalsBanner />
          <JoinEventCard onJoined={setJustJoined} />
        </aside>

        <div className="min-w-0 space-y-8">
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
                  <ul className="grid gap-2.5 xl:grid-cols-2">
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
