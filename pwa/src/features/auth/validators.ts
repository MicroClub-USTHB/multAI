/**
 * Form validators. The password rules are the backend's
 * (backend/app/schemas: 8+ chars, upper, lower, digit, special character).
 * Each returns the error text, or null when the value is valid.
 */

const EMAIL = /^[\w.+-]+@([\w-]+\.)+[\w-]{2,}$/
const SPECIAL = /[!@#$%^&*(),.?":{}|<>_]/

export function validateEmail(value: string): null | string {
  if (!value) return 'Email is required'
  if (!EMAIL.test(value)) return 'Please enter a valid email'
  return null
}

/** Sign-in only checks presence: the server is the judge of a wrong password. */
export function validateLoginPassword(value: string): null | string {
  return value ? null : 'Password is required'
}

export function validateNewPassword(value: string): null | string {
  if (!value) return 'Password is required'
  if (value.length < 8) return 'Use at least 8 characters'
  if (!/[A-Z]/.test(value)) return 'Add an uppercase letter'
  if (!/[a-z]/.test(value)) return 'Add a lowercase letter'
  if (!/[0-9]/.test(value)) return 'Add a number'
  if (!SPECIAL.test(value)) return 'Add a special character'
  return null
}

export function validateConfirmPassword(value: string, password: string): null | string {
  if (!value) return 'Please confirm your password'
  return value !== password ? "Passwords don't match" : null
}

/** Number of password rules met, 0..5. */
export function passwordStrength(value: string): number {
  return [
    value.length >= 8,
    /[A-Z]/.test(value),
    /[a-z]/.test(value),
    /[0-9]/.test(value),
    SPECIAL.test(value),
  ].filter(Boolean).length
}

/** Bars lit on the four-bar meter: all four only when the form accepts. */
export function strengthBars(value: string): number {
  const rules = passwordStrength(value)
  return rules === 5 ? 4 : Math.max(1, Math.min(rules, 3))
}
