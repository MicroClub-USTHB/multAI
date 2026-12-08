import type { ReactNode } from 'react'

import { BrandLogoFull, BrandLogoMark } from '../../components/brand/BrandLogo'
import { Mascot } from '../../components/brand/Mascot'

/**
 * The web login (frontend/src/routes/auth/login.tsx): from `lg` a navy brand
 * side next to the form side; below it, the form side alone: light dotted page,
 * logo + pill header, a white card with the mascot peeking over it, and a small
 * footer.
 */
export function AuthShell({ children }: { children: ReactNode }) {
  return (
    <div className="bg-navy text-paper grid min-h-dvh lg:grid-cols-[1.25fr_1fr]">
      <section className="relative hidden overflow-hidden lg:block">
        <BrandLogoMark className="pointer-events-none absolute -bottom-32 -left-24 h-[760px] w-auto opacity-[0.14]" />
        <div className="relative flex h-full flex-col justify-between p-16">
          <BrandLogoFull className="h-12 w-auto self-start" />
          <div>
            <p className="text-[clamp(2.75rem,4.6vw,4.5rem)] leading-[1.02] font-semibold tracking-[-0.035em]">
              Photos find
              <br />
              their people.
            </p>
            <p className="text-lavender/60 mt-6 max-w-sm text-base leading-relaxed">
              Your Micro Club event photos, found for you.
            </p>
          </div>
        </div>
      </section>

      <section className="light app-dots bg-background text-foreground pt-safe pb-safe flex min-h-dvh flex-col px-6 sm:px-12">
        <header className="flex items-center justify-between py-6 lg:py-8">
          <BrandLogoMark className="h-8 w-auto lg:invisible [&_path]:fill-[#00012C]" />
          <span className="bg-background rounded-full border border-[#00012C]/15 px-3 py-1 text-xs font-medium text-[#00012C]/60">
            Member app
          </span>
        </header>

        <main className="flex flex-1 items-center justify-center pt-20 pb-10">
          <div className="rise-in relative w-full max-w-[400px] rounded-2xl border border-[#00012C]/10 bg-white p-7 shadow-[0_1px_0_rgba(0,1,44,0.04),0_24px_48px_-24px_rgba(0,1,44,0.25)] sm:p-10">
            <Mascot className="absolute bottom-full left-1/2 -mb-[3px] h-24 w-auto -translate-x-1/2 drop-shadow-[0_6px_10px_rgba(0,1,44,0.18)]" />
            {children}
          </div>
        </main>

        <footer className="pb-6 text-center text-xs text-[#00012C]/45 lg:pb-8">
          Having trouble? Contact the Micro Club team.
        </footer>
      </section>
    </div>
  )
}

export function AuthHeading({ subtitle, title }: { subtitle: ReactNode; title: string }) {
  return (
    <>
      <h1 className="text-[2rem] leading-tight font-semibold tracking-[-0.03em]">{title}</h1>
      <p className="mt-2 text-[15px] leading-relaxed text-[#00012C]/60">{subtitle}</p>
    </>
  )
}

/** The divider + secondary line under the card's main action. */
export function AuthFootnote({ children }: { children: ReactNode }) {
  return (
    <>
      <div className="my-6 h-px bg-[#00012C]/10" />
      <p className="text-center text-sm text-[#00012C]/60">{children}</p>
    </>
  )
}
