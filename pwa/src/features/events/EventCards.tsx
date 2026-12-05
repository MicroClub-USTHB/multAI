import { Link } from '@tanstack/react-router'
import { clsx } from 'clsx'
import { Archive, ChevronRight } from 'lucide-react'

import { BrandLogoMark } from '../../components/brand/BrandLogo'
import { dateTile, type EventPhase, eventPhase, formatEventDate, type MemberEvent } from './api'

const PHASE_BADGE: Record<EventPhase, { className: string; label: string }> = {
  archived: { className: 'border-border text-muted-foreground', label: 'Archived' },
  live: { className: 'border-success/30 bg-success/10 text-success', label: 'Live' },
  past: { className: 'border-border text-muted-foreground', label: 'Ended' },
  upcoming: { className: 'border-lavender/25 bg-lavender/10 text-lavender', label: 'Upcoming' },
}

export function PhaseBadge({ phase }: { phase: EventPhase }) {
  const { className, label } = PHASE_BADGE[phase]
  return (
    <span
      className={clsx(
        'inline-flex shrink-0 items-center gap-1.5 rounded-full border px-2 py-0.5 text-[11px] font-semibold',
        className,
      )}
    >
      {phase === 'live' ? (
        <span className="relative flex size-1.5">
          <span className="bg-success absolute inset-0 animate-ping rounded-full opacity-75" />
          <span className="bg-success relative size-1.5 rounded-full" />
        </span>
      ) : null}
      {label}
    </span>
  )
}

/** Active event: calendar tile, name, dates and phase (ActiveEventsCard). */
export function EventCard({ event, highlight }: { event: MemberEvent; highlight?: boolean }) {
  const tile = dateTile(event.event_date)
  return (
    <Link
      className={clsx(
        'bg-card active:bg-accent flex items-center gap-4 rounded-xl border p-3 pr-4 transition-colors',
        highlight ? 'border-lavender/60 ring-lavender/20 ring-3' : 'border-border',
      )}
      params={{ eventId: event.id }}
      to="/events/$eventId"
    >
      <div className="bg-secondary flex size-14 shrink-0 flex-col items-center justify-center rounded-lg">
        <span className="text-lavender text-[10px] font-semibold tracking-wider">{tile.month}</span>
        <span className="text-xl leading-none font-semibold">{tile.day}</span>
      </div>
      <div className="min-w-0 flex-1">
        <p className="truncate font-semibold">{event.name}</p>
        <p className="text-muted-foreground mt-0.5 truncate text-sm">{formatEventDate(event)}</p>
      </div>
      <PhaseBadge phase={eventPhase(event)} />
    </Link>
  )
}

/** Archived event: a quieter row (ArchivedEventsCard). */
export function ArchivedEventRow({ event }: { event: MemberEvent }) {
  return (
    <Link
      className="active:bg-accent flex items-center gap-3 px-4 py-3 transition-colors"
      params={{ eventId: event.id }}
      to="/events/$eventId"
    >
      <Archive className="text-muted-foreground size-4 shrink-0" />
      <div className="min-w-0 flex-1">
        <p className="text-foreground/80 truncate text-sm font-medium">{event.name}</p>
        <p className="text-muted-foreground text-xs">{formatEventDate(event)}</p>
      </div>
      <ChevronRight className="text-muted-foreground size-4 shrink-0" />
    </Link>
  )
}

/** Grid tile of the Events tab. Real covers (first photo) come with the photos part. */
export function EventTile({ event }: { event: MemberEvent }) {
  const phase = eventPhase(event)
  return (
    <Link className="group block" params={{ eventId: event.id }} to="/events/$eventId">
      <div className="from-secondary to-card border-border relative aspect-[4/5] overflow-hidden rounded-xl border bg-gradient-to-br">
        <BrandLogoMark className="absolute -right-6 -bottom-8 h-32 w-auto opacity-[0.12]" />
        <div className="absolute top-2.5 left-2.5">
          <PhaseBadge phase={phase} />
        </div>
        <div className="absolute inset-x-3 bottom-3">
          <p className="line-clamp-2 leading-snug font-semibold">{event.name}</p>
        </div>
      </div>
      <p className="text-muted-foreground mt-1.5 px-0.5 text-xs">{formatEventDate(event)}</p>
    </Link>
  )
}
