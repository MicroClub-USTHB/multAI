import { describe, expect, it } from 'vitest'

import {
  passwordStrength,
  strengthBars,
  validateConfirmPassword,
  validateEmail,
  validateLoginPassword,
  validateNewPassword,
} from './validators'

describe('validators', () => {
  it('checks the email', () => {
    expect(validateEmail('')).toBe('Email is required')
    expect(validateEmail('nope')).toBe('Please enter a valid email')
    expect(validateEmail('member+tag@example.com')).toBeNull()
  })

  it('only requires a password to sign in', () => {
    expect(validateLoginPassword('')).toBe('Password is required')
    expect(validateLoginPassword('x')).toBeNull()
  })

  it('applies the backend password rules one at a time', () => {
    expect(validateNewPassword('short')).toBe('Use at least 8 characters')
    expect(validateNewPassword('validpass@1')).toBe('Add an uppercase letter')
    expect(validateNewPassword('ValidPass123')).toBe('Add a special character')
    expect(validateNewPassword('ValidPass@123')).toBeNull()
  })

  it('checks the confirmation', () => {
    expect(validateConfirmPassword('', 'a')).toBe('Please confirm your password')
    expect(validateConfirmPassword('a', 'b')).toBe("Passwords don't match")
    expect(validateConfirmPassword('a', 'a')).toBeNull()
  })

  it('scores password strength from 0 to 5', () => {
    expect(passwordStrength('')).toBe(0)
    expect(passwordStrength('abc')).toBe(1)
    expect(passwordStrength('ValidPass@123')).toBe(5)
  })
})

describe('strength meter', () => {
  it('fills all four bars only for a password the form accepts', () => {
    // Four rules of five: no special character, a hyphen is not one.
    expect(validateNewPassword('Local-test-password-1')).not.toBeNull()
    expect(strengthBars('Local-test-password-1')).toBe(3)
    expect(validateNewPassword('Local-test-password-1!')).toBeNull()
    expect(strengthBars('Local-test-password-1!')).toBe(4)
    expect(strengthBars('a')).toBe(1)
  })
})
