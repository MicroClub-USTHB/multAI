import { queryOptions } from '@tanstack/react-query'

import { apiJson } from '../../lib/api'

export type Decision = 'approved' | 'pending' | 'rejected'

export type Approval = {
  decided_at: null | string
  decision: Decision
  id: string
  photo_id: string
}

export const approvalKeys = {
  all: ['approvals'] as const,
  list: (status: Decision) => ['approvals', status] as const,
}

export function approvalsQuery(status: Decision) {
  return queryOptions({
    queryFn: () => apiJson<Approval[]>(`/user/photos/approvals?status=${status}&limit=100`),
    queryKey: approvalKeys.list(status),
  })
}

/**
 * Status of the photo after the decision: it goes public once everyone in it
 * accepts. If anyone refuses, it is `in_review` until the team decides.
 */
export type PhotoStatus = 'approved' | 'in_review' | 'pending'

export function decide(photoId: string, decision: 'approved' | 'rejected'): Promise<PhotoStatus> {
  return apiJson<{ photo_status: PhotoStatus }>(
    `/user/photos/${encodeURIComponent(photoId)}/decision`,
    {
      body: { decision },
      method: 'POST',
    },
  ).then((r) => r.photo_status)
}

export function decisionMessage(decision: 'approved' | 'rejected', status: PhotoStatus): string {
  if (decision === 'rejected') return 'Thanks. The photo is hidden while the team reviews it.'
  if (status === 'in_review') return 'Thanks. Someone else refused it, so the team will decide.'
  if (status === 'approved') return 'Photo approved. It is now in your gallery.'
  return 'Thanks. It goes public once everyone in it accepts.'
}

/** Puts the approval opened from a notification first. */
export function focusFirst(approvals: Approval[], photoId: string | undefined): Approval[] {
  if (!photoId) return approvals
  const i = approvals.findIndex((a) => a.photo_id === photoId)
  if (i <= 0) return approvals
  return [approvals[i], ...approvals.slice(0, i), ...approvals.slice(i + 1)]
}
