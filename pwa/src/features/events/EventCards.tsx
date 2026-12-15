import { useQuery } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { clsx } from 'clsx'

import folderBackStroke from '../../assets/figma/folder/back-stroke.svg'
import folderBack from '../../assets/figma/folder/back.svg'
import folderFrontStroke from '../../assets/figma/folder/front-stroke.svg'
import folderFront from '../../assets/figma/folder/front.svg'
import { API_BASE } from '../../lib/api'
import { eventCoverTransition, eventTitleTransition } from '../../lib/motion'
import { useOnScreen } from '../../lib/useOnScreen'
import { eventCoverQuery } from '../photos/queries'
import { useThumbnail } from '../photos/thumbnails'
import { type EventPhase, eventPhase, type MemberEvent } from './api'

const PHASE_BADGE: Record<EventPhase, { className: string; label: string }> = {
  archived: { className: 'border-border bg-muted text-muted-foreground', label: 'Archived' },
  live: { className: 'border-success/30 bg-success/10 text-success', label: 'Live' },
  past: { className: 'border-border bg-muted text-muted-foreground', label: 'Ended' },
  upcoming: { className: 'border-border bg-accent text-accent-foreground', label: 'Upcoming' },
}

export function PhaseBadge({ phase }: { phase: EventPhase }) {
  const { className, label } = PHASE_BADGE[phase]
  return (
    <span
      className={clsx(
        'inline-flex shrink-0 items-center gap-1.5 rounded-full border px-2 py-0.5 text-xs font-medium',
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

/**
 * Figma "gallery_folder": a 145 × 138 folder built from the Figma layers (back
 * panel, two tilted photos, frosted front panel), the event's tag on the front,
 * then the name and photo count. The photos are the event's two newest; the
 * tag shows the event's initials until events have a logo (issue #143).
 * Hover/tap fans the photos out.
 */
export function EventFolder({ event }: { event: MemberEvent }) {
  const [ref, onScreen] = useOnScreen<HTMLAnchorElement>()
  const cover = useQuery({ ...eventCoverQuery(event.id), enabled: onScreen })
  const [first, second] = cover.data?.photoIds ?? []
  const total = cover.data?.total
  const phase = eventPhase(event)
  const tint = safeColor(event.logo_color)

  return (
    <Link
      className="group focus-visible:ring-ring flex flex-col items-center gap-3 rounded-xl outline-none focus-visible:ring-4"
      params={{ eventId: event.id }}
      ref={ref}
      to="/events/$eventId"
    >
      <div className="relative h-[138px] w-[145px] transition-transform duration-300 ease-[cubic-bezier(0.2,0.8,0.2,1)] group-hover:-translate-y-1 group-active:scale-[0.97]">
        {/* Back panel */}
        <div className="absolute inset-[7.25%_0_0_0]">
          <img
            alt=""
            className="absolute inset-[-3.13%_-2.76%] size-[calc(100%+5.52%)] max-w-none"
            src={folderBack}
          />
          <img alt="" className="absolute inset-0 size-full" src={folderBackStroke} />
        </div>
        {/* Two photos tucked in the folder */}
        <Paper
          className="top-[31px] left-[0px] h-[94.6px] w-[91.8px] -rotate-[10.69deg] group-hover:-translate-x-1.5 group-hover:-translate-y-2 group-hover:-rotate-[16deg]"
          enabled={onScreen}
          photoId={first ?? null}
          transitionName={first ? eventCoverTransition(event.id) : undefined}
        />
        <Paper
          className="top-[26px] left-[58px] h-[89.9px] w-[90.1px] rotate-[12.65deg] group-hover:translate-x-1.5 group-hover:-translate-y-2.5 group-hover:rotate-[18deg]"
          enabled={onScreen}
          photoId={second ?? first ?? null}
        />
        {/* Frosted front panel, tinted with the logo's main colour when the event has one */}
        <div className="absolute inset-[36.96%_0_0_0]">
          <div className="absolute inset-0 rounded-[18px] backdrop-blur-[6px]" />
          <img
            alt=""
            className="absolute inset-[-11.84%_-7.1%] size-[calc(100%+14.2%)] max-w-none"
            src={folderFront}
          />
          {tint ? (
            <div
              className="absolute inset-0 rounded-[18px]"
              style={{
                background: `linear-gradient(180deg, color-mix(in srgb, ${tint} 22%, transparent) 0%, color-mix(in srgb, ${tint} 55%, transparent) 100%)`,
              }}
            />
          ) : null}
          <img alt="" className="absolute inset-0 size-full" src={folderFrontStroke} />
        </div>
        {/* The event logo on the front; its initials until the event has one */}
        {event.logo_url ? (
          <img
            alt=""
            className="absolute top-[71px] left-5 h-[26px] max-w-[60px] object-contain drop-shadow-[0_1px_2px_rgba(0,0,0,0.25)]"
            src={`${API_BASE}${event.logo_url}`}
          />
        ) : (
          <span className="font-heading absolute top-[73px] left-5 max-w-[100px] truncate rounded-[2px] border border-black bg-white px-1 py-0.5 text-[13px] leading-none font-extrabold tracking-wide text-black uppercase">
            {initials(event.name)}
          </span>
        )}
        {phase === 'live' ? (
          <span className="absolute right-2 bottom-2">
            <PhaseBadge phase={phase} />
          </span>
        ) : null}
      </div>
      <div className="w-full text-center">
        <p
          className="text-foreground truncate text-lg font-medium"
          style={{ viewTransitionName: eventTitleTransition(event.id) }}
        >
          {event.name}
        </p>
        <p className="text-muted-foreground text-xs">
          {total === undefined ? ' ' : `${total} photo${total === 1 ? '' : 's'}`}
        </p>
      </div>
    </Link>
  )
}

function Paper({
  className,
  enabled,
  photoId,
  transitionName,
}: {
  className: string
  enabled: boolean
  photoId: null | string
  /** Morphs this photo into the event page's cover. */
  transitionName?: string
}) {
  const thumb = useThumbnail(photoId, enabled)
  return (
    <div
      className={clsx(
        'from-secondary to-ring absolute overflow-hidden rounded-[10.5px] bg-gradient-to-br shadow-[-2px_0_3.5px_rgba(9,34,115,0.25),3px_4px_10.5px_-2px_rgba(9,34,115,0.5)] transition-transform duration-300 ease-[cubic-bezier(0.2,0.8,0.2,1)]',
        className,
      )}
      style={transitionName ? { viewTransitionName: transitionName } : undefined}
    >
      {thumb.url ? (
        <img
          alt=""
          className="size-full animate-[fade-in_300ms_ease-out] object-cover"
          decoding="async"
          src={thumb.url}
        />
      ) : null}
    </div>
  )
}

/** "Micro Club Hackathon" -> "MCH"; a single word keeps up to 6 letters. */
function initials(name: string): string {
  const words = name
    .trim()
    .split(/\s+/)
    .filter((w) => /[a-z]/i.test(w))
  if (words.length === 1) return words[0].slice(0, 6)
  return words
    .slice(0, 4)
    .map((w) => w[0])
    .join('')
}

/** Only a plain hex colour goes into a style attribute. */
function safeColor(value: null | string | undefined): null | string {
  return value && /^#[0-9a-f]{6}$/i.test(value) ? value : null
}
