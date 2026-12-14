import type { PhotoReview } from './types'

export function refusedBy(review: PhotoReview): string {
  const first = review.requested_by_name || review.requested_by_email || 'A former member'
  const others = review.refused - 1
  if (others < 1) return `${first} refused this photo`
  return `${first} and ${others} ${others === 1 ? 'other' : 'others'} refused this photo`
}

export function answersSummary(review: PhotoReview): string {
  const waiting = review.people - review.accepted - review.refused
  const summary = `${review.accepted} of ${review.people} accepted`
  return waiting > 0 ? `${summary}, ${waiting} not answered` : summary
}
