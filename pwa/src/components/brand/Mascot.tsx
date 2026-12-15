import { clsx } from 'clsx'
import { useId } from 'react'

import bodyGlow from '../../assets/figma/mascot/body-glow.svg'
import bodyMask from '../../assets/figma/mascot/body-mask.svg'
import body from '../../assets/figma/mascot/body.svg'
import eyes from '../../assets/figma/mascot/eyes.svg'
import pupils from '../../assets/figma/mascot/pupils.svg'

/**
 * Where the mascot looks (Figma ui / Animations):
 * - `idle`: default, eyes forward, blinks now and then
 * - `down`: looks down at the form (typing the e-mail)
 * - `up`: looks away (typing the password)
 * - `sad`: drooping lids (an error)
 */
export type MascotMood = 'down' | 'idle' | 'sad' | 'up'

const PUPIL_SHIFT: Record<MascotMood, string> = {
  down: 'translate(0px, 5px)',
  idle: 'translate(0px, 0px)',
  sad: 'translate(0px, 3px)',
  up: 'translate(0px, -15px)',
}

/**
 * The MultiAI blob, built from the Figma layers (Login, node 36:6350) in their
 * Figma positions. The animations are our own: float, blink, and eyes that move
 * with `mood`.
 */
export function Mascot({
  className,
  float = true,
  mood = 'idle',
}: {
  className?: string
  float?: boolean
  mood?: MascotMood
}) {
  const id = useId().replace(/:/g, '')
  return (
    <svg
      aria-hidden
      // Decoration only: its glow spills past the box, and must not catch taps meant for what is under it.
      className={clsx(
        'mascot pointer-events-none overflow-visible',
        float && 'mascot-float',
        className,
      )}
      viewBox="0 0 135.198 138"
    >
      <defs>
        <mask
          height="138"
          id={`m${id}`}
          maskUnits="userSpaceOnUse"
          style={{ maskType: 'alpha' }}
          width="135.198"
          x="0"
          y="0"
        >
          <image height="138" href={bodyMask} width="135.198" />
        </mask>
      </defs>
      <image height="138" href={body} style={{ mixBlendMode: 'hard-light' }} width="135.198" />
      <g mask={`url(#m${id})`} style={{ mixBlendMode: 'hard-light' }}>
        {/* Figma: 170.924 px box at -17.51, image inset -39.79% */}
        <image height="306.94" href={bodyGlow} width="306.94" x="-85.52" y="-85.52" />
      </g>
      <g className="mascot-eyes">
        <image height="39.313" href={eyes} width="57.878" x="40.41" y="48.05" />
        {/* Lids for `sad`: body-coloured caps that slide down over the eyes. */}
        <clipPath id={`c${id}`}>
          <rect height="39.313" width="57.878" x="40.41" y="48.05" />
        </clipPath>
        <g clipPath={`url(#c${id})`}>
          <g
            className="transition-transform duration-300 ease-out"
            style={{ transform: mood === 'sad' ? 'translateY(0px)' : 'translateY(-24px)' }}
          >
            <path d="M38 40 L70 40 L68 60 Q55 55 40 62 Z" fill="#1d22c9" />
            <path d="M68 40 L101 40 L99 62 Q85 55 70 60 Z" fill="#1d22c9" />
          </g>
        </g>
        <g
          className="transition-transform duration-300 ease-[cubic-bezier(0.2,0.8,0.2,1)]"
          style={{ transform: PUPIL_SHIFT[mood] }}
        >
          <image height="10.181" href={pupils} width="27.302" x="55.69" y="69.71" />
        </g>
      </g>
    </svg>
  )
}
