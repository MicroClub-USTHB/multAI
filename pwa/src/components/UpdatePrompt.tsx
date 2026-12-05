import { useRegisterSW } from 'virtual:pwa-register/react'

const HOUR = 60 * 60 * 1000

/**
 * Registers the service worker. When a new version is deployed (Watchtower
 * restarts the container), the member gets a banner instead of silently running
 * stale code until every tab is closed.
 */
export function UpdatePrompt() {
  const {
    needRefresh: [needRefresh, setNeedRefresh],
    updateServiceWorker,
  } = useRegisterSW({
    onRegisteredSW(_url, registration) {
      if (!registration) return
      setInterval(() => void registration.update(), HOUR)
    },
  })

  if (!needRefresh) return null

  return (
    <div className="pt-safe fixed inset-x-0 top-0 z-50 mx-auto flex max-w-[480px] justify-center p-4">
      <div className="bg-card border-border flex w-full items-center gap-3 rounded-xl border p-3 text-sm shadow-lg">
        <p className="flex-1">A new version is available.</p>
        <button
          className="text-muted-foreground px-3 py-2 font-medium"
          onClick={() => setNeedRefresh(false)}
          type="button"
        >
          Later
        </button>
        <button
          className="bg-primary text-primary-foreground rounded-md px-3 py-2 font-medium"
          onClick={() => void updateServiceWorker(true)}
          type="button"
        >
          Update
        </button>
      </div>
    </div>
  )
}
