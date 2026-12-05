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
