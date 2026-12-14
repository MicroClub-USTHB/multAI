import type { ReactNode } from 'react'

import { BrandLogoFull } from '../../components/brand/BrandLogo'
import { Mascot, type MascotMood } from '../../components/brand/Mascot'

/**
 * Figma ui / Login and Signup: a white page, the mascot centred at the top,
 * then a centred title and the form in a 375 px column.
 *
 * Desktop (not in Figma): from `lg` a primary brand panel sits on the left with
 * a large mascot; the form column stays as on the phone.
 */
export function AuthShell({ children, mood = 'idle' }: { children: ReactNode; mood?: MascotMood }) {
  return (
    <div className="bg-background text-foreground grid min-h-dvh lg:grid-cols-[1.1fr_1fr]">
      <section className="bg-primary text-primary-foreground relative hidden overflow-hidden lg:flex lg:flex-col lg:justify-between lg:p-14">
        <div
          aria-hidden
          className="absolute -top-40 -right-40 size-[520px] rounded-full bg-white/10 blur-3xl"
        />
        <div
          aria-hidden
          className="absolute -bottom-48 -left-32 size-[460px] rounded-full bg-[#000350]/40 blur-3xl"
        />
        <BrandLogoFull className="relative h-10 w-auto self-start" />
        <Mascot
          className="relative mx-auto h-64 w-auto drop-shadow-[0_30px_40px_rgba(0,3,80,0.45)]"
          mood={mood}
        />
        <div className="relative">
          <p className="font-heading text-4xl font-semibold tracking-[-0.02em]">
            Your memories are just a click away.
          </p>
          <p className="text-primary-foreground/70 mt-3 max-w-sm text-lg">
            Micro Club covers every event. MultiAI finds you in every shot.
          </p>
        </div>
      </section>

      <main className="pt-safe pb-safe flex min-h-dvh flex-col items-center justify-center px-6 py-10">
        <div className="w-full max-w-[375px]">
          <Mascot className="mx-auto mb-12 h-[138px] w-auto lg:hidden" mood={mood} />
          {children}
        </div>
      </main>
    </div>
  )
}

/** Figma: header-sm semibold in primary, then paragraph-md medium. */
export function AuthHeading({ subtitle, title }: { subtitle: ReactNode; title: string }) {
  return (
    <div className="mb-8 text-center">
      <h1 className="text-primary text-3xl font-semibold">{title}</h1>
      <p className="text-foreground mt-2 text-base font-medium">{subtitle}</p>
    </div>
  )
}

/** Figma: "Don't have an account? Sign Up" under the main button. */
export function AuthFootnote({ children }: { children: ReactNode }) {
  return <p className="text-muted-foreground mt-1 text-center text-sm leading-[38px]">{children}</p>
}
