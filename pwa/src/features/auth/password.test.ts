import { describe, expect, it } from 'vitest'

import { passwordProblems } from './password'

describe('passwordProblems', () => {
  it('accepts a password the backend accepts', () => {
    expect(passwordProblems('ValidPass@123')).toEqual([])
  })

  it('lists every missing rule', () => {
    expect(passwordProblems('abc')).toEqual([
      '8 caractères minimum',
      'une majuscule',
      'un chiffre',
      'un caractère spécial',
    ])
  })
})
