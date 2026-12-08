import { describe, expect, it } from 'vitest'

import type { Device } from '../auth/api'

import { signedInDevices } from './devices'

const device = (id: string, signed_in: boolean): Device => ({
  device_name: id,
  device_type: 'web',
  id,
  signed_in,
})

describe('signedInDevices', () => {
  it('hides signed-out devices and lists this one first', () => {
    const me = {
      devices: [device('old', false), device('phone', true), device('this', true)],
      sessions: { device_id: 'this', last_active: '' },
    }
    expect(signedInDevices(me).map((d) => d.id)).toEqual(['this', 'phone'])
  })

  it('always keeps the current device', () => {
    const me = {
      devices: [device('this', false)],
      sessions: { device_id: 'this', last_active: '' },
    }
    expect(signedInDevices(me).map((d) => d.id)).toEqual(['this'])
  })
})
