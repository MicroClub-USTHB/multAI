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
 * accepts. If anyone asks to remove it, it is `in_review` until the team decides.
 * `not_me`: the member said it is not them, so only they left it.
 */
export type PhotoStatus = 'approved' | 'in_review' | 'not_me' | 'pending'

export type RemovalReason = 'looks' | 'not_me' | 'other' | 'privacy'
export type Removal = { note?: string; reason: RemovalReason }

export const REMOVAL_REASONS: { label: string; value: RemovalReason }[] = [
  { label: "I don't look good in it", value: 'looks' },
  { label: 'Privacy', value: 'privacy' },
  { label: "It's not me", value: 'not_me' },
  { label: 'Other', value: 'other' },
]
export const NOTE_MAX_LENGTH = 300

/** Accepts the photo, or with `removal` asks the team to remove it. */
export function decide(photoId: string, removal?: Removal): Promise<PhotoStatus> {
  return apiJson<{ photo_status: PhotoStatus }>(
    `/user/photos/${encodeURIComponent(photoId)}/decision`,
    {
      body: removal ? { decision: 'rejected', ...removal } : { decision: 'approved' },
      method: 'POST',
    },
  ).then((r) => r.photo_status)
}

/**
 * "Accept all": accepts the given photos in one request (at most 200, the
 * API's limit). Only the photos the member has on screen are sent, never
 * every photo waiting for them, so nothing they haven't seen is accepted.
 * Returns each photo's status; `skipped` when it no longer waited for them.
 */
export function decideAll(photoIds: string[]): Promise<Record<string, BulkStatus>> {
  return apiJson<{ results: Record<string, BulkStatus> }>('/user/photos/approvals/decision', {
    body: { decision: 'approved', photo_ids: photoIds },
    method: 'POST',
  }).then((r) => r.results)
}

export const ACCEPT_ALL_MAX = 200

export type BulkStatus = PhotoStatus | 'rejected' | 'skipped'

/** What "Accept all" did, in one sentence. */
export function acceptAllMessage(results: Record<string, BulkStatus>): string {
  const statuses = Object.values(results)
  const count = (status: BulkStatus) => statuses.filter((s) => s === status).length
  const accepted = statuses.length - count('skipped')
  if (accepted === 0) return 'These photos were already decided.'
  const parts = [`${accepted} photo${accepted === 1 ? '' : 's'} accepted.`]
  const published = count('approved')
  const waiting = count('pending')
  const review = count('in_review')
  if (published) parts.push(`${published} ${published === 1 ? 'is' : 'are'} now in your gallery.`)
  if (waiting)
    parts.push(
      `${waiting} ${waiting === 1 ? 'waits' : 'wait'} for the others in ${waiting === 1 ? 'it' : 'them'}.`,
    )
  if (review)
    parts.push(
      `${review} ${review === 1 ? 'is' : 'are'} with the team, as someone asked to remove ${review === 1 ? 'it' : 'them'}.`,
    )
  return parts.join(' ')
}

export function decisionMessage(decision: 'approved' | 'rejected', status: PhotoStatus): string {
  if (status === 'not_me') return 'Removed from your photos. The others in it keep it.'
  if (decision === 'rejected') return 'Request sent. The photo is hidden while the team reviews it.'
  if (status === 'in_review')
    return 'Thanks. Someone else asked to remove it, so the team will decide.'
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
