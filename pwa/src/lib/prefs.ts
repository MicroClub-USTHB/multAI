/**
 * Small per-device flags. Storage can be unavailable (private mode), so every
 * access is guarded and falls back to the default.
 */

const ONBOARDING_KEY = 'multai.onboarding_seen'

export function hasSeenOnboarding(): boolean {
  try {
    return localStorage.getItem(ONBOARDING_KEY) === '1'
  } catch {
    return false
  }
}

export function markOnboardingSeen(): void {
  try {
    localStorage.setItem(ONBOARDING_KEY, '1')
  } catch {
    // ignore: the introduction will just show again next time
  }
}

export type Theme = 'dark' | 'light'
const THEME_KEY = 'multai.theme'

/** The theme picked on Profile; light (Figma's default) until the member changes it. */
export function readTheme(): Theme {
  try {
    return localStorage.getItem(THEME_KEY) === 'dark' ? 'dark' : 'light'
  } catch {
    return 'light'
  }
}

/** Applies the theme to <html> and remembers it. */
export function applyTheme(theme: Theme, remember = true): void {
  document.documentElement.classList.toggle('dark', theme === 'dark')
  document
    .querySelector('meta[name="theme-color"]')
    ?.setAttribute('content', theme === 'dark' ? '#00012c' : '#ffffff')
  if (!remember) return
  try {
    localStorage.setItem(THEME_KEY, theme)
  } catch {
    // ignore: the theme just won't be remembered
  }
}

const PHOTOS_SEEN_KEY = 'multai.photos_seen_at'

/** When the member last opened their gallery (ISO time), or null the first time. */
export function readPhotosSeenAt(): null | string {
  try {
    return localStorage.getItem(PHOTOS_SEEN_KEY)
  } catch {
    return null
  }
}

/** Remembers the newest photo the member has now seen. */
export function markPhotosSeen(at: string): void {
  try {
    const seen = localStorage.getItem(PHOTOS_SEEN_KEY)
    if (!seen || at > seen) localStorage.setItem(PHOTOS_SEEN_KEY, at)
  } catch {
    // ignore: new photos will just be celebrated again
  }
}
