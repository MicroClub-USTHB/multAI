import { describe, expect, it } from 'vitest'

import {
  passwordStrength,
  validateConfirmPassword,
  validateEmail,
  validateLoginPassword,
  validateNewPassword,
} from './validators'

describe('validators (same messages as the Flutter app)', () => {
  it('checks the email', () => {
    expect(validateEmail('')).toBe('Email is required')
    expect(validateEmail('nope')).toBe('Please enter a valid email')
    expect(validateEmail('member@example.com')).toBeNull()
  })

  it('checks the login password rule by rule', () => {
    expect(validateLoginPassword('')).toBe('Password is required')
    expect(validateLoginPassword('short')).toBe('Password must be at least 8 characters')
    expect(validateLoginPassword('validpass@1')).toBe('Password must include an uppercase letter')
    expect(validateLoginPassword('ValidPass@123')).toBeNull()
  })

  it('checks the new password and its confirmation', () => {
    expect(validateNewPassword('ValidPass123')).toBe('Au moins un caractère spécial')
    expect(validateNewPassword('ValidPass@123')).toBeNull()
    expect(validateConfirmPassword('a', 'b')).toBe('Les mots de passe ne correspondent pas')
    expect(validateConfirmPassword('a', 'a')).toBeNull()
  })

  it('scores password strength from 0 to 5', () => {
    expect(passwordStrength('')).toBe(0)
    expect(passwordStrength('abc')).toBe(1)
    expect(passwordStrength('ValidPass@123')).toBe(5)
  })
})
