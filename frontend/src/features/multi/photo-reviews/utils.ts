import type { PhotoReview, RemovalReason, RemovalRequest } from './types'

const REASONS: Record<RemovalReason, string> = {
  looks: "I don't look good in it",
  privacy: 'Privacy',
  not_me: "It's not me",
  other: 'Other',
}

export function requesterName(request: RemovalRequest): string {
  return request.name || request.email || 'A member'
}

export function reasonText(request: RemovalRequest): string {
  if (!request.reason) return 'No reason given'
  return request.note ? `${REASONS[request.reason]}: ${request.note}` : REASONS[request.reason]
}

export function requestedBy(review: PhotoReview): string {
  const [first] = review.requests
  if (!first) return 'A former member asked to remove this photo'
  const others = review.requests.length - 1
  if (others < 1) return `${requesterName(first)} asked to remove this photo`
  return `${requesterName(first)} and ${others} ${others === 1 ? 'other' : 'others'} asked to remove this photo`
}

export function answersSummary(review: PhotoReview): string {
  const waiting = review.people - review.accepted - review.refused
  const summary = `${review.accepted} of ${review.people} accepted the photo`
  return waiting > 0 ? `${summary}, ${waiting} not answered` : summary
}
