import { RefreshCw, WifiOff } from 'lucide-react'

import { Mascot } from '../../components/brand/Mascot'
import { Button } from '../../components/ui'

/** Cold start: the Figma mascot hops over its shadow on the lavender gradient while the session loads. */
export function SplashScreen() {
  return (
    <div
      aria-busy
      aria-label="Loading MultiAI"
      className="from-secondary to-background flex min-h-dvh flex-col items-center justify-center gap-8 bg-gradient-to-b"
      role="status"
    >
      <div aria-hidden className="flex flex-col items-center">
        <div className="splash-hop">
          <Mascot className="h-36 w-auto" float={false} />
        </div>
        <div className="splash-shadow" />
      </div>
      <p className="text-primary animate-[fade-in_600ms_ease-out] text-2xl font-semibold">
        MultiAi
      </p>
    </div>
  )
}

/** Shown when the session can't be loaded (no network, server down). */
export function OfflineScreen({ onRetry }: { onRetry: () => void }) {
  return (
    <div className="bg-background text-foreground pt-safe pb-safe flex min-h-dvh flex-col px-6">
      <main className="rise-in flex flex-1 flex-col items-center justify-center text-center">
        <Mascot className="h-24 w-auto" mood="sad" />
        <div className="text-muted-foreground mt-6 flex items-center gap-2 text-sm font-medium">
          <WifiOff className="size-4" />
          You&apos;re offline
        </div>
        <h1 className="text-primary mt-3 text-3xl font-semibold">Can&apos;t reach MultiAI</h1>
        <p className="text-muted-foreground mt-2 max-w-xs text-base">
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
