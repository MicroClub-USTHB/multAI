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

/**
 * Browsers that can install the app but never fire `beforeinstallprompt`, so the
 * member has to be told where the menu item is. iPadOS reports a Mac user agent,
 * and is told apart by its touch screen. Safari on a Mac installs with Add to Dock
 * (Safari 17 and later). Firefox on a desktop cannot install at all.
 */
export function manualInstall(
  userAgent: string,
  maxTouchPoints: number,
): 'ios' | 'mac-safari' | null {
  if (/iPhone|iPad|iPod/.test(userAgent)) return 'ios'
  if (/Macintosh/.test(userAgent) && maxTouchPoints > 1) return 'ios'
  const safari =
    /Safari\//.test(userAgent) && !/Chrome\/|Chromium\/|Edg\/|Firefox\//.test(userAgent)
  if (/Macintosh/.test(userAgent) && safari) return 'mac-safari'
  return null
}

function hasTouchScreen(): boolean {
  return window.matchMedia('(pointer: coarse)').matches
}

function wasDismissed(): boolean {
  try {
    return localStorage.getItem(DISMISS_KEY) === '1'
  } catch {
    return false
  }
}

/**
 * Invites the member to install the app. Chrome and Edge, on phones and
 * desktops, give us an install prompt; iOS and Safari on a Mac have none, so we
 * say where the menu item is (on iOS it also matters: push only works once
 * installed).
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

  const manual = manualInstall(navigator.userAgent, navigator.maxTouchPoints)
  if (hidden || (!promptEvent && !manual)) return null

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
    <div className="bg-card border-border fixed inset-x-4 bottom-[calc(5rem+env(safe-area-inset-bottom))] z-30 mx-auto flex max-w-[448px] items-center gap-3 rounded-xl border p-3 text-left shadow-lg md:inset-x-auto md:right-6 md:bottom-6 md:w-96">
      <img
        alt=""
        className="size-10 shrink-0 rounded-lg"
        src={`${import.meta.env.BASE_URL}pwa-192x192.png`}
      />
      <div className="min-w-0 flex-1 text-sm">
        <p className="font-semibold">Install MultiAI</p>
        {promptEvent ? (
          <p className="text-muted-foreground">
            {hasTouchScreen()
              ? 'Open it straight from your home screen.'
              : 'Open it in its own window, from your desktop or dock.'}
          </p>
        ) : manual === 'mac-safari' ? (
          <p className="text-muted-foreground">
            In Safari, choose File then &quot;Add to Dock&quot;.
          </p>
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
