/**
 * The backend binds every session to a device (physical_device_id, device_name,
 * device_type) and caps active sessions per user. A browser has no hardware id,
 * so the PWA makes one up once and keeps it. It is an identifier, not a secret.
 */

const DEVICE_ID_KEY = 'multai.device_id'
let memoryDeviceId: null | string = null

export function getDeviceId(): string {
  try {
    const stored = localStorage.getItem(DEVICE_ID_KEY)
    if (stored) return stored
    const created = crypto.randomUUID()
    localStorage.setItem(DEVICE_ID_KEY, created)
    return created
  } catch {
    // Private mode or blocked storage: one id per page load.
    memoryDeviceId ??= crypto.randomUUID()
    return memoryDeviceId
  }
}

export function getDeviceName(userAgent: string = navigator.userAgent): string {
  const browser = /Edg\//.test(userAgent)
    ? 'Edge'
    : /SamsungBrowser\//.test(userAgent)
      ? 'Samsung Internet'
      : /Firefox\/|FxiOS\//.test(userAgent)
        ? 'Firefox'
        : /Chrome\/|CriOS\//.test(userAgent)
          ? 'Chrome'
          : /Safari\//.test(userAgent)
            ? 'Safari'
            : 'Navigateur'
  const os = /iPhone|iPad|iPod/.test(userAgent)
    ? 'iOS'
    : /Android/.test(userAgent)
      ? 'Android'
      : /Mac OS X/.test(userAgent)
        ? 'macOS'
        : /Windows/.test(userAgent)
          ? 'Windows'
          : /Linux/.test(userAgent)
            ? 'Linux'
            : null
  return os ? `${browser} sur ${os}` : browser
}

export function deviceFields() {
  return {
    device_name: getDeviceName(),
    device_type: 'web',
    physical_device_id: getDeviceId(),
  }
}
