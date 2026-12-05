import { RefreshCw, WifiOff } from 'lucide-react'

import { BrandLogoFull } from '../../components/brand/BrandLogo'
import { BrandSplash } from '../../components/brand/BrandSplash'
import { Mascot } from '../../components/brand/Mascot'
import { Button } from '../../components/ui'

/** Cold-start screen: the web's BrandSplash (the face hops while the session loads). */
export function SplashScreen() {
  return <BrandSplash className="min-h-dvh" label="Loading MultiAI" />
}

/** Shown when the session can't be loaded (no network, server down). */
export function OfflineScreen({ onRetry }: { onRetry: () => void }) {
  return (
    <div className="bg-navy text-paper pt-safe pb-safe flex min-h-dvh flex-col px-6">
      <header className="py-6">
        <BrandLogoFull className="h-8 w-auto" />
      </header>
      <main className="rise-in flex flex-1 flex-col items-center justify-center text-center">
        <Mascot className="h-24 w-auto" />
        <div className="text-lavender/80 mt-6 flex items-center gap-2 text-sm font-medium">
          <WifiOff className="size-4" />
          You&apos;re offline
        </div>
        <h1 className="mt-3 text-[1.75rem] leading-tight font-semibold tracking-[-0.03em]">
          Can&apos;t reach MultiAI
        </h1>
        <p className="text-lavender/60 mt-2 max-w-xs text-[15px] leading-relaxed">
          Check your connection, then try again.
        </p>
        <Button className="mt-8 px-5" onClick={onRetry}>
          <RefreshCw className="size-4" />
          Try again
        </Button>
      </main>
    </div>
  )
}
