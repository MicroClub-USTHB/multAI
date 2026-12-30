import { api } from '@/shared/api/client'

import type { UploadRequestGroup, UploadRequestGroupListResponse } from './types'

export function listUploadGroups(scope: 'my' | 'all') {
  return api.get<UploadRequestGroupListResponse>('/staff/uploads/groups', { scope })
}

export function getUploadGroupDetails(
  groupId: string,
  { includePhotos = true }: { includePhotos?: boolean } = {},
) {
  return api.get<UploadRequestGroup>(`/staff/uploads/groups/${groupId}`, {
    include_photos: includePhotos ? undefined : 'false',
  })
}

export function approveUploadGroup(groupId: string) {
  return api.post<UploadRequestGroup>(`/staff/uploads/groups/${groupId}/approve`)
}

/** Starts a stopped Drive import again, after the photos it already saved. Admin only. */
export function resumeUploadGroupImport(groupId: string) {
  return api.post<UploadRequestGroup>(`/staff/drive/groups/${groupId}/resume`)
}

export function rejectUploadGroup(groupId: string, reason?: string) {
  return api.post<UploadRequestGroup>(`/staff/uploads/groups/${groupId}/reject`, {
    reason: reason ?? null,
  })
}

export function getPhotoPreviewUrl(requestId: string, photoId: string) {
  return api.blobUrl(`/staff/uploads/${requestId}/photos/${photoId}/preview`)
}
