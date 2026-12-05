import { Share, X } from 'lucide-react'
import { useEffect, useState } from 'react'

const DISMISS_KEY = 'multai.install_hint_dismissed'

type InstallPromptEvent = Event & {
  prompt: () => Promise<void>
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed' }>
}

function isStandalone(): boolean {
  return (
    window.matchMedia('(display-mode: standalone)').matches ||
    (navigator as Navigator & { standalone?: boolean }).standalone === true
  )
}

function isIos(): boolean {
  return /iPhone|iPad|iPod/.test(navigator.userAgent)
}

function wasDismissed(): boolean {
  try {
    return localStorage.getItem(DISMISS_KEY) === '1'
  } catch {
    return false
  }
}

/**
 * Invites the member to add the app to the home screen. Chrome/Android gives us
 * an install prompt; iOS has none, so we explain the Share > "Sur l'écran
 * d'accueil" steps (it also matters there: push only works once installed).
 */
export function InstallHint() {
  const [promptEvent, setPromptEvent] = useState<InstallPromptEvent | null>(null)
  const [hidden, setHidden] = useState(() => isStandalone() || wasDismissed())

  useEffect(() => {
    const onPrompt = (event: Event) => {
      event.preventDefault()
      setPromptEvent(event as InstallPromptEvent)
    }
    const onInstalled = () => setHidden(true)
    window.addEventListener('beforeinstallprompt', onPrompt)
    window.addEventListener('appinstalled', onInstalled)
    return () => {
      window.removeEventListener('beforeinstallprompt', onPrompt)
      window.removeEventListener('appinstalled', onInstalled)
    }
  }, [])

  if (hidden || (!promptEvent && !isIos())) return null

  const dismiss = () => {
    setHidden(true)
    try {
      localStorage.setItem(DISMISS_KEY, '1')
    } catch {
      // ignore
    }
  }

  const install = async () => {
    if (!promptEvent) return
    await promptEvent.prompt()
    const { outcome } = await promptEvent.userChoice
    if (outcome === 'accepted') setHidden(true)
    setPromptEvent(null)
  }

  return (
    <div className="border-line bg-surface fixed inset-x-3 bottom-[calc(4.75rem+env(safe-area-inset-bottom))] z-30 mx-auto flex max-w-lg items-center gap-3 rounded-2xl border p-3 shadow-lg">
      <img alt="" className="size-10 rounded-xl" src="/pwa-192x192.png" />
      <div className="flex-1 text-sm">
        <p className="font-semibold">Installe MultAI</p>
        {promptEvent ? (
          <p className="text-muted">Accès direct depuis ton écran d'accueil.</p>
        ) : (
          <p className="text-muted">
            Touche <Share aria-label="Partager" className="inline size-4 align-text-bottom" /> puis
            « Sur l'écran d'accueil ».
          </p>
        )}
      </div>
      {promptEvent ? (
        <button
          className="bg-brand rounded-xl px-3 py-2 text-sm font-semibold text-white"
          onClick={install}
          type="button"
        >
          Installer
        </button>
      ) : null}
      <button aria-label="Fermer" className="text-muted p-1" onClick={dismiss} type="button">
        <X className="size-5" />
      </button>
    </div>
  )
}
