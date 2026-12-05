/**
 * Small per-device preferences, mirroring what the Flutter app keeps in
 * AppLocalStorage: the theme (ThemeCubit, dark by default) and whether the
 * onboarding was already shown. Storage can be unavailable (private mode), so
 * every access is guarded and falls back to the defaults.
 */

const THEME_KEY = 'multai.theme_mode'
const ONBOARDING_KEY = 'multai.onboarding_seen'

export type ThemeMode = 'dark' | 'light' | 'system'

function read(key: string): null | string {
  try {
    return localStorage.getItem(key)
  } catch {
    return null
  }
}

function write(key: string, value: string): void {
  try {
    localStorage.setItem(key, value)
  } catch {
    // ignore: the preference just won't survive a reload
  }
}

export function getThemeMode(): ThemeMode {
  const saved = read(THEME_KEY)
  return saved === 'light' || saved === 'system' ? saved : 'dark'
}

export function applyTheme(mode: ThemeMode = getThemeMode()): void {
  const light =
    mode === 'light' ||
    (mode === 'system' && window.matchMedia('(prefers-color-scheme: light)').matches)
  document.documentElement.dataset.theme = light ? 'light' : 'dark'
}

export function setThemeMode(mode: ThemeMode): void {
  write(THEME_KEY, mode)
  applyTheme(mode)
}

export function hasSeenOnboarding(): boolean {
  return read(ONBOARDING_KEY) === '1'
}

export function markOnboardingSeen(): void {
  write(ONBOARDING_KEY, '1')
}
