import { useNavigate } from '@tanstack/react-router'
import { clsx } from 'clsx'
import { type CSSProperties, useRef, useState } from 'react'

import { Icon } from '../../components/icons'
import { AccentBar } from '../../components/ui'
import { shuffledOnboardingImages } from '../../lib/images'
import { H_PAD, hc, ICON_SIZE, wc } from '../../lib/layout'
import { markOnboardingSeen } from '../../lib/prefs'

type Slide = { description: string; image: string; secondImage?: string; title: string }

/** OnboardingItem.createSlides (core/constants/onboarding_content.dart). */
function createSlides(): Slide[] {
  const [a, b, c, d] = shuffledOnboardingImages()
  return [
    {
      description: 'Join Micro Club events — our team captures every moment for you.',
      image: a,
      title: 'Your events,\ncaptured.',
    },
    {
      description: 'Our AI finds your face across every photo from every event.',
      image: b,
      secondImage: d,
      title: 'Found\nautomatically.',
    },
    {
      description: 'View, approve and download your photos whenever you want.',
      image: c,
      title: 'Keep your\nmoments.',
    },
  ]
}

/** Port of features/onboarding/presentation/screens/onboarding_screen.dart. */
export function OnboardingPage() {
  const navigate = useNavigate()
  const [slides] = useState(createSlides)
  const [page, setPage] = useState(0)
  const pager = useRef<HTMLDivElement>(null)
  const isLast = page === slides.length - 1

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
    <div className="bg-background relative h-dvh overflow-hidden">
      {/* PageView: native horizontal swipe with snapping. */}
      <div
        className="pt-safe flex h-full snap-x snap-mandatory [scrollbar-width:none] overflow-x-auto overscroll-x-contain [&::-webkit-scrollbar]:hidden"
        onScroll={(e) => {
          const el = e.currentTarget
          setPage(Math.round(el.scrollLeft / el.clientWidth))
        }}
        ref={pager}
      >
        {slides.map((slide, i) => (
          <OnboardingCard index={i} key={slide.title} slide={slide} />
        ))}
      </div>

      <div className="pt-safe absolute top-0 right-0">
        <button
          aria-hidden={isLast}
          className={clsx(
            't-label-large text-primary-accent font-semibold transition-opacity duration-200',
            isLast && 'pointer-events-none opacity-0',
          )}
          onClick={complete}
          style={{ padding: `${hc(14)} ${H_PAD}` }}
          tabIndex={isLast ? -1 : 0}
          type="button"
        >
          Skip
        </button>
      </div>

      <div
        className="pb-safe absolute inset-x-0 bottom-0 flex items-center justify-between"
        style={{ padding: `0 ${H_PAD} ${hc(36)}` }}
      >
        <div aria-label={`Slide ${page + 1} of ${slides.length}`} className="flex" role="img">
          {slides.map((slide, i) => (
            <div
              className={clsx(
                'h-[2px] rounded-[1px] transition-[width,background-color] duration-300 ease-out',
                i === page ? 'bg-primary-accent' : 'bg-subtitle-text/30',
              )}
              key={slide.title}
              style={{ marginRight: wc(6), width: wc(i === page ? 28 : 12) }}
            />
          ))}
        </div>
        <button
          aria-label={isLast ? 'Get started' : 'Next'}
          className={clsx(
            'border-primary-accent flex items-center justify-center rounded-full border-[1.5px] transition-colors duration-250',
            isLast ? 'bg-primary-accent text-white' : 'text-primary-accent bg-transparent',
          )}
          onClick={next}
          style={{ height: wc(60), width: wc(60) }}
          type="button"
        >
          <Icon
            name={isLast ? 'checkRounded' : 'arrowForwardRounded'}
            style={{ height: ICON_SIZE, width: ICON_SIZE }}
          />
        </button>
      </div>
    </div>
  )
}

/** widgets/onboarding_card.dart: composition (54 % of the height), then the text. */
function OnboardingCard({ index, slide }: { index: number; slide: Slide }) {
  const H = 'calc(var(--h) * 0.54)'
  const h = (f: number) => `calc(${H} * ${f})`

  return (
    <section className="flex h-full w-full shrink-0 snap-start snap-always flex-col">
      <div aria-hidden className="relative shrink-0 overflow-hidden" style={{ height: H }}>
        {index === 0 ? (
          <>
            <Circle
              className="bg-primary-accent"
              style={{ height: h(0.76), right: h(-0.08), top: h(-0.14), width: h(0.76) }}
            />
            <Photo
              src={slide.image}
              style={{ borderRadius: 20, height: h(0.7), left: H_PAD, top: h(0.06), width: h(0.6) }}
            />
            <Circle
              className="bg-primary-accent/28"
              style={{ bottom: h(0.06), height: 26, right: wc(56), width: 26 }}
            />
          </>
        ) : index === 1 ? (
          <>
            <Circle
              className="bg-primary-accent/10"
              style={{ height: h(0.66), left: wc(-36), top: h(-0.1), width: h(0.66) }}
            />
            <Photo
              className="rounded-full"
              src={slide.image}
              style={{ height: h(0.52), left: H_PAD, top: h(0.1), width: h(0.52) }}
            />
            {slide.secondImage ? (
              <Photo
                className="rounded-full"
                src={slide.secondImage}
                style={{ height: h(0.34), right: wc(28), top: 0, width: h(0.34) }}
              />
            ) : null}
            <Circle
              className="bg-surface border-primary-accent/30 border"
              style={{ bottom: h(0.1), height: 16, right: h(0.27), width: 16 }}
            />
          </>
        ) : (
          <>
            <Circle
              className="bg-primary-accent/12"
              style={{ height: h(0.7), right: h(-0.1), top: h(-0.18), width: h(0.7) }}
            />
            <Photo
              className="rounded-full"
              src={slide.image}
              style={{
                height: h(0.6),
                left: `calc(50% - ${h(0.3)})`,
                top: h(0.07),
                width: h(0.6),
              }}
            />
            <Circle
              className="bg-primary-accent"
              style={{ bottom: h(0.08), height: 20, left: wc(44), width: 20 }}
            />
          </>
        )}
      </div>

      <div
        className="flex flex-1 flex-col justify-center"
        style={{ padding: `${hc(28)} ${H_PAD} 0` }}
      >
        <AccentBar />
        <h2 className="t-display-small text-primary-text mt-[18px] leading-[1.1] whitespace-pre-line">
          {slide.title}
        </h2>
        <p className="t-body-medium text-secondary-text mt-3 text-[15px] leading-[1.55]">
          {slide.description}
        </p>
      </div>
      <div className="pb-safe box-content h-[100px] shrink-0" />
    </section>
  )
}

function Circle({ className, style }: { className: string; style: CSSProperties }) {
  return <div className={clsx('absolute rounded-full', className)} style={style} />
}

function Photo({
  className,
  src,
  style,
}: {
  className?: string
  src: string
  style: CSSProperties
}) {
  const [loaded, setLoaded] = useState(false)
  return (
    <img
      alt=""
      className={clsx('absolute object-cover transition-opacity duration-200 ease-out', className)}
      onLoad={() => setLoaded(true)}
      src={src}
      style={{ ...style, opacity: loaded ? 1 : 0 }}
    />
  )
}
