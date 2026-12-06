import { beforeEach, describe, expect, it } from 'vitest'

import { displayEmail, mcidErrorMessage, mcidLoginUrl } from './mcid'

describe('mcidLoginUrl', () => {
  beforeEach(() => localStorage.clear())

  it('starts the redirect on the backend with this device', () => {
    const url = new URL(mcidLoginUrl(), 'https://multai.test')

    expect(url.pathname).toBe('/api/user/auth/web/mcdi/login')
    expect(url.searchParams.get('device_type')).toBe('web')
    expect(url.searchParams.get('device_name')).toBeTruthy()
    expect(url.searchParams.get('physical_device_id')).toMatch(/^[0-9a-f-]{36}$/)
  })

  it('keeps the same device id from one sign-in to the next', () => {
    const first = new URL(mcidLoginUrl(), 'https://multai.test').searchParams
    const second = new URL(mcidLoginUrl(), 'https://multai.test').searchParams

    expect(second.get('physical_device_id')).toBe(first.get('physical_device_id'))
  })
})

describe('mcidErrorMessage', () => {
  it('explains why MCID sign-in was refused', () => {
    expect(mcidErrorMessage('not_member')).toMatch(/Micro Club members/)
    expect(mcidErrorMessage('no_email')).toMatch(/no email/)
  })

  it('has a generic message for an unknown reason', () => {
    expect(mcidErrorMessage('server')).toBe('MCID sign-in failed. Please try again.')
  })

  it('says nothing when there was no error', () => {
    expect(mcidErrorMessage(undefined)).toBeNull()
    expect(mcidErrorMessage('')).toBeNull()
  })
})

describe('displayEmail', () => {
  it('shows a real email and hides the MCID placeholder', () => {
    expect(displayEmail('sara@example.com')).toBe('sara@example.com')
    expect(displayEmail('mcid-123@mcid.invalid')).toBe('Signed in with MCID')
    expect(displayEmail(null)).toBe('')
  })
})
