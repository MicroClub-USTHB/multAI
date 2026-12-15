/**
 * Shared motion values, so every animation in the app moves the same way.
 * Strong ease-out for things entering or answering a touch; the iOS drawer
 * curve for things that travel across the screen.
 */
export const EASE_OUT = 'cubic-bezier(0.23, 1, 0.32, 1)'
export const EASE_DRAWER = 'cubic-bezier(0.32, 0.72, 0, 1)'

/**
 * view-transition-name values shared by an event's card and its page, so the
 * browser morphs one into the other (router: defaultViewTransition).
 */
export const eventCoverTransition = (eventId: string) => `event-cover-${eventId}`
export const eventTitleTransition = (eventId: string) => `event-title-${eventId}`

/** Whether page changes animate through the View Transitions API. */
export const HAS_VIEW_TRANSITIONS =
  typeof document !== 'undefined' && 'startViewTransition' in document

/** True when the member asked their device for less motion. */
export function prefersReducedMotion(): boolean {
  return (
    typeof window !== 'undefined' &&
    window.matchMedia?.('(prefers-reduced-motion: reduce)').matches === true
  )
}

/** Box of a rectangle, centre and size, in viewport pixels. */
export type Box = { height: number; left: number; top: number; width: number }

/**
 * The transform and clip that make `target` (an image shown contained) look
 * like `source` (its tile, cropped to cover): scaled to cover the tile,
 * centred on it, and clipped to its shape. Animating from these values to
 * none grows the tile into the full-size photo.
 */
export function coverFrom(source: Box, target: Box, radius = 4) {
  const scale = Math.max(source.width / target.width, source.height / target.height)
  const dx = source.left + source.width / 2 - (target.left + target.width / 2)
  const dy = source.top + source.height / 2 - (target.top + target.height / 2)
  const insetY = Math.max(0, (target.height - source.height / scale) / 2)
  const insetX = Math.max(0, (target.width - source.width / scale) / 2)
  return {
    clipPath: `inset(${insetY}px ${insetX}px round ${radius / scale}px)`,
    transform: `translate(${dx}px, ${dy}px) scale(${scale})`,
  }
}

/** Whether a box is at least partly on screen. */
export function onScreen(box: Box): boolean {
  return (
    box.width > 0 &&
    box.top < window.innerHeight &&
    box.top + box.height > 0 &&
    box.left < window.innerWidth &&
    box.left + box.width > 0
  )
}
