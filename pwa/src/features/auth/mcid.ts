import { API_BASE } from '../../lib/api'
import { deviceFields } from '../../lib/device'

/**
 * Sign in with MCID (Micro Club members): a full-page redirect, not a fetch.
 * The backend sends the browser to MCID and, once the member is back, to the
 * app with the session cookie set; the session is then picked up on start
 * like any other. A failure comes back as /login?mcid_error=<reason>.
 */
export function mcidLoginUrl(): string {
  const params = new URLSearchParams(deviceFields())
  return `${API_BASE}/user/auth/web/mcdi/login?${params.toString()}`
}

const MESSAGES: Record<string, string> = {
  blocked: 'This account is blocked.',
  cancelled: 'Sign-in with MCID was cancelled.',
  email_taken: 'This email is already linked to another Micro Club account.',
  expired: 'The sign-in took too long or was started in another tab. Please try again.',
  no_email:
    'Your Micro Club (Discord) account has no email address. Add one in Discord, or sign up with your email.',
  not_member: 'MCID sign-in is for Micro Club members. Create an account with your email instead.',
  unavailable: 'MCID sign-in is not available right now. Use your email and password.',
}

const FALLBACK = 'MCID sign-in failed. Please try again.'

/** The message for a ?mcid_error= reason, or null when there is none. */
export function mcidErrorMessage(reason: unknown): null | string {
  if (typeof reason !== 'string' || !reason) return null
  return MESSAGES[reason] ?? FALLBACK
}

/** The member's email as shown in the app. An MCID account without an email
 * is stored under a placeholder address the member never typed: hide it. */
export function displayEmail(email: null | string | undefined): string {
  if (!email) return ''
  return email.endsWith('@mcid.invalid') ? 'Signed in with MCID' : email
}
