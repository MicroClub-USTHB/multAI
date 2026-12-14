import { useNavigate } from '@tanstack/react-router'
import { clsx } from 'clsx'
import { ArrowRight, Check } from 'lucide-react'
import { useRef, useState } from 'react'

import { Mascot } from '../../components/brand/Mascot'
import { CtaButton } from '../../components/ui'
import { markOnboardingSeen } from '../../lib/prefs'

const SLIDES = [
  {
    text: "Micro Club's team covers every event. MultiAI finds you in every shot.",
    title: 'Photos find\ntheir people.',
  },
  {
    text: 'Enroll your face once. We match it across every event you join.',
    title: 'One selfie,\nevery photo.',
  },
  {
    text: 'Approve, download and share your photos whenever you want.',
    title: 'Yours to\nkeep.',
  },
]

/**
 * First-launch introduction, in the style of the brand side of the web login:
 * navy page, full logo, giant faded mark, big tight headline.
 */
export function OnboardingPage() {
  const navigate = useNavigate()
  const [page, setPage] = useState(0)
  const pager = useRef<HTMLDivElement>(null)
  const isLast = page === SLIDES.length - 1

  const complete = () => {
    markOnboardingSeen()
    void navigate({ replace: true, to: '/login' })
  }

  const next = () => {
    const el = pager.current
    if (isLast || !el) complete()
    else el.scrollTo({ behavior: 'smooth', left: (page + 1) * el.clientWidth })
  }

  return (
    <div className="bg-primary text-primary-foreground relative flex h-dvh flex-col overflow-hidden">
      <div
        aria-hidden
        className="pointer-events-none absolute -top-32 -right-32 size-[420px] rounded-full bg-white/10 blur-3xl"
      />
      <div
        aria-hidden
        className="pointer-events-none absolute -bottom-40 -left-32 size-[420px] rounded-full bg-[#000350]/40 blur-3xl"
      />

      <header className="pt-safe relative flex w-full items-center justify-between px-6 md:mx-auto md:max-w-3xl">
        <div className="flex items-center gap-2 py-6">
          <Mascot className="h-8 w-auto" float={false} />
          <span className="text-xl font-semibold">MultiAi</span>
        </div>
        <button
          aria-hidden={isLast}
          className={clsx(
            'rounded-full border border-white/25 px-3 py-1 text-xs font-medium text-white/80 transition-opacity',
            isLast && 'pointer-events-none opacity-0',
          )}
          onClick={complete}
          tabIndex={isLast ? -1 : 0}
          type="button"
        >
          Skip
        </button>
      </header>

      {/* The mascot looks around as the slides change. */}
      <Mascot
        className="relative mx-auto mt-[6vh] h-[22vh] max-h-44 w-auto drop-shadow-[0_30px_40px_rgba(0,3,80,0.45)]"
        mood={page === 1 ? 'down' : page === 2 ? 'up' : 'idle'}
      />

      <div
        className="relative flex w-full flex-1 snap-x snap-mandatory [scrollbar-width:none] overflow-x-auto overscroll-x-contain md:mx-auto md:max-w-3xl [&::-webkit-scrollbar]:hidden"
        onScroll={(e) => {
          const el = e.currentTarget
          setPage(Math.round(el.scrollLeft / el.clientWidth))
        }}
        ref={pager}
      >
        {SLIDES.map((slide) => (
          <section
            className="flex w-full shrink-0 snap-start snap-always flex-col justify-end px-6 pb-10"
            key={slide.title}
          >
            <h1 className="text-[clamp(2.5rem,12vw,3.25rem)] leading-[1.02] font-semibold tracking-[-0.035em] whitespace-pre-line">
              {slide.title}
            </h1>
            <p className="mt-5 max-w-sm text-base leading-relaxed text-white/75">{slide.text}</p>
          </section>
        ))}
      </div>

      <footer className="pb-safe relative w-full px-6 md:mx-auto md:max-w-3xl">
        <div
          className="flex items-center gap-1.5 pb-6"
          role="img"
          aria-label={`Slide ${page + 1} of ${SLIDES.length}`}
        >
          {SLIDES.map((slide, i) => (
            <span
              className={clsx(
                'h-1 rounded-full transition-all duration-300',
                i === page ? 'w-6 bg-white' : 'w-1.5 bg-white/35',
              )}
              key={slide.title}
            />
          ))}
        </div>
        <CtaButton
          className="mb-6 md:max-w-xs"
          inverted
          icon={isLast ? Check : ArrowRight}
          label={isLast ? 'Get started' : 'Next'}
          onClick={next}
        />
      </footer>
    </div>
  )
}
