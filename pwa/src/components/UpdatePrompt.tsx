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
    <div className="pt-safe fixed inset-x-0 top-0 z-50 flex justify-center p-3">
      <div className="bg-fg text-bg flex w-full max-w-lg items-center gap-3 rounded-2xl p-3 text-sm shadow-lg">
        <p className="flex-1">Une nouvelle version est disponible.</p>
        <button
          className="rounded-xl px-3 py-2 font-medium opacity-70"
          onClick={() => setNeedRefresh(false)}
          type="button"
        >
          Plus tard
        </button>
        <button
          className="bg-brand rounded-xl px-3 py-2 font-semibold text-white"
          onClick={() => void updateServiceWorker(true)}
          type="button"
        >
          Mettre à jour
        </button>
      </div>
    </div>
  )
}
