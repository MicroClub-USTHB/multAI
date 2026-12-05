import type { Device, Me } from '../auth/api'

/**
 * Devices that still hold a session, this one first. The API lists every
 * device ever used; the ones whose session was evicted or expired are hidden.
 */
export function signedInDevices(me: Pick<Me, 'devices' | 'sessions'>): Device[] {
  const current = me.sessions?.device_id
  return me.devices
    .filter((d) => d.signed_in || d.id === current)
    .sort((a, b) => Number(b.id === current) - Number(a.id === current))
}
