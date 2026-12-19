import { describe, expect, it } from 'vitest'

import { validateDeletion, validateName } from './api'

describe('validateName', () => {
  it('needs a name of at most 100 characters, like the API', () => {
    expect(validateName('  ')).toBe('Please enter your name')
    expect(validateName('x'.repeat(101))).toBe('Use 100 characters or fewer')
    expect(validateName('  Adem ')).toBeNull()
  })
})

describe('validateDeletion', () => {
  it('asks for the password of an account that has one', () => {
    expect(validateDeletion('', true)).toBe('Please enter your password')
    expect(validateDeletion('secret', true)).toBeNull()
  })

  it('asks an account without a password to type the word', () => {
    expect(validateDeletion('', false)).toBe('Type DELETE to confirm')
    expect(validateDeletion('yes', false)).toBe('Type DELETE to confirm')
    expect(validateDeletion(' delete ', false)).toBeNull()
  })
})
