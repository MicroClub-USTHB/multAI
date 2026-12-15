import { Check, X } from 'lucide-react'
import { type ReactNode, useRef, useState } from 'react'

import { EASE_DRAWER, EASE_OUT, prefersReducedMotion } from '../../lib/motion'

/** How far, or how fast (px/ms), a swipe has to go to count. */
const DISTANCE = 110
const VELOCITY = 0.5
/** Movement before a press becomes a drag, so taps and scrolling still work. */
const SLOP = 8

export type SwipeSide = 'left' | 'right'

/**
 * A card the member can swipe: right to accept, left to ask for removal. It
 * tilts with the finger and glows green or red; let go past the line (or
 * flick it) and it flies off that side, otherwise it settles back. The
 * buttons on the card keep working; this is a shortcut, not the only way.
 *
 * `onSwipe` returns whether the card should stay gone: false (the removal
 * dialog was cancelled, the request failed) brings it back.
 */
export function SwipeDecision({
  children,
  disabled,
  onSwipe,
}: {
  children: ReactNode
  disabled?: boolean
  onSwipe: (side: SwipeSide) => Promise<boolean> | boolean
}) {
  const card = useRef<HTMLDivElement>(null)
  const start = useRef<null | { at: number; dragging: boolean; id: number; x: number; y: number }>(
    null,
  )
  const [dx, setDx] = useState(0)
  const [gone, setGone] = useState(false)

  const place = (x: number) => {
    setDx(x)
    if (card.current)
      card.current.style.transform = x ? `translateX(${x}px) rotate(${x / 22}deg)` : ''
  }

  const settle = (from: number) => {
    place(0)
    card.current?.animate(
      [{ transform: `translateX(${from}px) rotate(${from / 22}deg)` }, { transform: 'none' }],
      { duration: prefersReducedMotion() ? 1 : 320, easing: EASE_DRAWER },
    )
  }

  const flyOut = async (side: SwipeSide, from: number) => {
    const el = card.current
    if (!el) return
    setGone(true)
    const to = (side === 'right' ? 1 : -1) * (window.innerWidth + el.offsetWidth)
    const out = el.animate(
      [
        { opacity: 1, transform: `translateX(${from}px) rotate(${from / 22}deg)` },
        { opacity: 0, transform: `translateX(${to}px) rotate(${to / 22}deg)` },
      ],
      { duration: prefersReducedMotion() ? 1 : 300, easing: EASE_OUT, fill: 'forwards' },
    )
    await out.finished.catch(() => {})
    const stays = await onSwipe(side)
    if (stays) return
    // Not gone after all: back it comes, from the side it left.
    out.cancel()
    place(0)
    setGone(false)
    el.animate(
      [
        { opacity: 0, transform: `translateX(${to / 3}px) rotate(${to / 66}deg)` },
        { opacity: 1, transform: 'none' },
      ],
      { duration: prefersReducedMotion() ? 1 : 380, easing: EASE_DRAWER },
    )
  }

  const progress = Math.min(Math.abs(dx) / DISTANCE, 1)
  const side: null | SwipeSide = dx > 0 ? 'right' : dx < 0 ? 'left' : null

  return (
    <div
      className="relative touch-pan-y select-none"
      onClickCapture={(e) => {
        // The press was a drag: don't also open the photo or press a button.
        if (start.current?.dragging) e.stopPropagation()
      }}
      onPointerCancel={() => {
        if (start.current?.dragging) settle(dx)
        start.current = null
      }}
      onPointerDown={(e) => {
        if (disabled || gone || start.current) return
        // Only the first finger drives the card.
        start.current = {
          at: e.timeStamp,
          dragging: false,
          id: e.pointerId,
          x: e.clientX,
          y: e.clientY,
        }
      }}
      onPointerMove={(e) => {
        const s = start.current
        if (!s || s.id !== e.pointerId) return
        const x = e.clientX - s.x
        if (!s.dragging) {
          // Mostly sideways past the slop: a swipe. Mostly up or down: a scroll, let it be.
          if (Math.abs(e.clientY - s.y) > SLOP && Math.abs(e.clientY - s.y) > Math.abs(x)) {
            start.current = null
            return
          }
          if (Math.abs(x) < SLOP) return
          s.dragging = true
          e.currentTarget.setPointerCapture(e.pointerId)
        }
        place(x)
      }}
      onPointerUp={(e) => {
        const s = start.current
        if (!s || s.id !== e.pointerId) return
        if (!s.dragging) {
          start.current = null
          return
        }
        const x = e.clientX - s.x
        const fast = Math.abs(x) / Math.max(e.timeStamp - s.at, 1) > VELOCITY && Math.abs(x) > 30
        // Cleared on the next tick, after the click this release may fire.
        setTimeout(() => (start.current = null))
        if (Math.abs(x) > DISTANCE || fast) void flyOut(x > 0 ? 'right' : 'left', x)
        else settle(x)
      }}
    >
      <div className="relative" ref={card}>
        {children}
        {/* Green or red wash, with the decision it will make, growing with the swipe. */}
        <div
          aria-hidden
          className={`pointer-events-none absolute inset-0 flex items-start rounded-2xl border-2 p-4 ${
            side === 'right'
              ? 'border-success bg-success/15 justify-start'
              : 'border-destructive bg-destructive/15 justify-end'
          }`}
          style={{ opacity: side ? progress : 0 }}
        >
          <span
            className={`flex items-center gap-1.5 rounded-full px-3 py-1.5 text-sm font-semibold text-white shadow-md ${
              side === 'right' ? 'bg-success -rotate-6' : 'bg-destructive rotate-6'
            }`}
            style={{ transform: `scale(${0.8 + progress * 0.2})` }}
          >
            {side === 'right' ? <Check className="size-4" /> : <X className="size-4" />}
            {side === 'right' ? 'Accept' : 'Request removal'}
          </span>
        </div>
      </div>
    </div>
  )
}
