import { describe, expect, it } from 'vitest'

import { validateName } from './api'

describe('validateName', () => {
  it('needs a name of at most 100 characters, like the API', () => {
    expect(validateName('  ')).toBe('Please enter your name')
    expect(validateName('x'.repeat(101))).toBe('Use 100 characters or fewer')
    expect(validateName('  Adem ')).toBeNull()
  })
})
