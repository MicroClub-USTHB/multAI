import type { ReactNode } from 'react'

import { BrandLogoMark } from '../../components/brand/BrandLogo'
import { Mascot } from '../../components/brand/Mascot'

/**
 * The form side of the web login (frontend/src/routes/auth/login.tsx), which
 * is what the web shows on a phone: light dotted page, logo + pill header, a
 * white card with the mascot peeking over it, and a small footer.
 */
export function AuthShell({ children }: { children: ReactNode }) {
  return (
    <div className="light app-dots bg-background text-foreground pt-safe pb-safe flex min-h-dvh flex-col px-6">
      <header className="flex items-center justify-between py-6">
        <BrandLogoMark className="h-8 w-auto [&_path]:fill-[#00012C]" />
        <span className="bg-background rounded-full border border-[#00012C]/15 px-3 py-1 text-xs font-medium text-[#00012C]/60">
          Member app
        </span>
      </header>

      <main className="flex flex-1 items-center justify-center pt-20 pb-10">
        <div className="rise-in relative w-full max-w-[400px] rounded-2xl border border-[#00012C]/10 bg-white p-7 shadow-[0_1px_0_rgba(0,1,44,0.04),0_24px_48px_-24px_rgba(0,1,44,0.25)]">
          <Mascot className="absolute bottom-full left-1/2 -mb-[3px] h-24 w-auto -translate-x-1/2 drop-shadow-[0_6px_10px_rgba(0,1,44,0.18)]" />
          {children}
        </div>
      </main>

      <footer className="pb-6 text-center text-xs text-[#00012C]/45">
        Having trouble? Contact the Micro Club team.
      </footer>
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
