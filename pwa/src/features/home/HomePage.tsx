import { LogOut } from 'lucide-react'

import { BrandLogoFull } from '../../components/brand/BrandLogo'
import { Mascot } from '../../components/brand/Mascot'
import { InstallHint } from '../../components/InstallHint'
import { Button } from '../../components/ui'
import { useSession } from '../auth/session'

/**
 * Temporary landing page once the member is signed in and enrolled. The events
 * and photos come with part 2 of the PWA.
 */
export function HomePage() {
  const { me, signOut } = useSession()

  return (
    <div className="app-dots-dark bg-background pt-safe pb-safe flex min-h-dvh flex-col px-6">
      <header className="flex items-center justify-between py-5">
        <BrandLogoFull className="h-7 w-auto" />
        <Button onClick={() => void signOut()} variant="ghost">
          <LogOut className="size-4" />
          Sign out
        </Button>
      </header>
      <main className="rise-in flex flex-1 flex-col items-center justify-center pb-24 text-center">
        <Mascot className="h-24 w-auto" />
        <h1 className="mt-6 text-[2rem] leading-tight font-semibold tracking-[-0.03em]">
          You&apos;re all set.
        </h1>
        <p className="text-muted-foreground mt-2 max-w-xs text-[15px] leading-relaxed">
          Signed in as <span className="text-foreground font-medium">{me?.email}</span>. Your events
          and photos will show up here.
        </p>
      </main>
      <InstallHint />
    </div>
  )
}
