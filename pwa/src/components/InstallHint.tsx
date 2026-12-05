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
    <div className="bg-card border-border fixed inset-x-4 bottom-[calc(5rem+env(safe-area-inset-bottom))] z-30 mx-auto flex max-w-[448px] items-center gap-3 rounded-xl border p-3 text-left shadow-lg">
      <img
        alt=""
        className="size-10 shrink-0 rounded-lg"
        src={`${import.meta.env.BASE_URL}pwa-192x192.png`}
      />
      <div className="min-w-0 flex-1 text-sm">
        <p className="font-semibold">Install MultiAI</p>
        {promptEvent ? (
          <p className="text-muted-foreground">Open it straight from your home screen.</p>
        ) : (
          <p className="text-muted-foreground">
            Tap <Share aria-label="Share" className="inline size-4 align-text-bottom" /> then
            &quot;Add to Home Screen&quot;.
          </p>
        )}
      </div>
      {promptEvent ? (
        <button
          className="bg-primary text-primary-foreground shrink-0 rounded-md px-3 py-2 text-sm font-medium"
          onClick={install}
          type="button"
        >
          Install
        </button>
      ) : null}
      <button
        aria-label="Close"
        className="text-muted-foreground shrink-0 p-1"
        onClick={dismiss}
        type="button"
      >
        <X className="size-5" />
      </button>
    </div>
  )
}
