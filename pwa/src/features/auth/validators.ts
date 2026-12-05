/**
 * Form validators, with the same rules and messages as the Flutter app:
 * - login: AppValidators (core/validators/validators.dart);
 * - register: Validators (core/utils/validators.dart) for the password fields.
 * Each returns the error text, or null when the value is valid.
 */

const EMAIL = /^[\w.-]+@([\w-]+\.)+[\w-]{2,}$/

export function validateEmail(value: string): null | string {
  if (!value) return 'Email is required'
  if (!EMAIL.test(value)) return 'Please enter a valid email'
  return null
}

/** AppValidators.validatePassword (login). */
export function validateLoginPassword(value: string): null | string {
  if (!value) return 'Password is required'
  if (value.length < 8) return 'Password must be at least 8 characters'
  if (!/[A-Z]/.test(value)) return 'Password must include an uppercase letter'
  if (!/[a-z]/.test(value)) return 'Password must include a lowercase letter'
  if (!/[0-9]/.test(value)) return 'Password must include a number'
  if (!/[!@#$%^&*(),.?":{}|<>_]/.test(value)) return 'Password must include a special character'
  return null
}

/** Validators.password (register). */
export function validateNewPassword(value: string): null | string {
  if (!value) return 'Ce champ est requis'
  if (value.length < 8) return 'Minimum 8 caractères'
  if (!/[A-Z]/.test(value)) return 'Au moins une majuscule'
  if (!/[a-z]/.test(value)) return 'Au moins une minuscule'
  if (!/[0-9]/.test(value)) return 'Au moins un chiffre'
  if (!/[!@#$%^&*(),.?":{}|<>]/.test(value)) return 'Au moins un caractère spécial'
  return null
}

/** Validators.confirmPassword (register). */
export function validateConfirmPassword(value: string, password: string): null | string {
  return value !== password ? 'Les mots de passe ne correspondent pas' : null
}

/** _PasswordStrengthIndicator in register_page.dart: 0..5 rules met. */
export function passwordStrength(value: string): number {
  let count = 0
  if (value.length >= 8) count++
  if (/[A-Z]/.test(value)) count++
  if (/[a-z]/.test(value)) count++
  if (/[0-9]/.test(value)) count++
  if (/[!@#$%^&*(),.?":{}|<>]/.test(value)) count++
  return count
}
