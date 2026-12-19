import { queryOptions } from '@tanstack/react-query'

import type { MeUser } from '../auth/api'

import { apiBlob, apiJson, CSRF_HEADER, setAccessToken } from '../../lib/api'
import { resizeToJpeg } from '../../lib/image'

export const avatarKey = ['me', 'avatar'] as const

/** The avatar is served behind auth, so it is fetched as a blob. */
export function avatarQuery(avatarUrl: null | string) {
  return queryOptions({
    enabled: Boolean(avatarUrl),
    queryFn: () => apiBlob(avatarUrl ?? ''),
    queryKey: [...avatarKey, avatarUrl],
    staleTime: Infinity,
  })
}

export function updateName(name: string): Promise<MeUser> {
  return apiJson<MeUser>('/user/auth/me/profile', { body: { name: name.trim() }, method: 'PATCH' })
}

/** Shrinks the picture to 512 px before upload (the API caps images at 5 MB). */
export async function uploadAvatar(file: File): Promise<MeUser> {
  let image: Blob = file
  try {
    image = await resizeToJpeg(file, 512, 0.88)
  } catch {
    // not decodable here (e.g. HEIC outside Safari): send the original
  }
  const form = new FormData()
  form.append('file', image, image === file ? file.name : 'avatar.jpg')
  return apiJson<MeUser>('/user/auth/me/avatar', { body: form, method: 'POST' })
}

/** Signs a device out of the account (its session goes with it). */
export function revokeDevice(deviceId: string): Promise<unknown> {
  return apiJson(`/user/auth/revoke-device?device_id=${encodeURIComponent(deviceId)}`, {
    method: 'POST',
  })
}

/** Removes the member's face; the account stays and asks for a face again. */
export function removeFace(): Promise<unknown> {
  return apiJson('/user/enroll', { method: 'DELETE' })
}

/** Deletes the account for good. `password` only for an account that has one. */
export async function deleteAccount(password: null | string): Promise<void> {
  await apiJson('/user/auth/web/delete-account', {
    body: { password },
    headers: CSRF_HEADER,
    method: 'POST',
  })
  setAccessToken(null)
}

/** The word a member without a password types to confirm. */
export const DELETE_WORD = 'DELETE'

export function validateDeletion(value: string, hasPassword: boolean): null | string {
  if (hasPassword) return value ? null : 'Please enter your password'
  return value.trim().toUpperCase() === DELETE_WORD ? null : `Type ${DELETE_WORD} to confirm`
}

export function validateName(name: string): null | string {
  const trimmed = name.trim()
  if (!trimmed) return 'Please enter your name'
  if (trimmed.length > 100) return 'Use 100 characters or fewer'
  return null
}
