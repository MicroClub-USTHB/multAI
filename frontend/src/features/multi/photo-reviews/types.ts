export type PhotoReviewStatus = 'pending' | 'approved' | 'rejected'

export type RemovalReason = 'looks' | 'privacy' | 'not_me' | 'other'

export interface RemovalRequest {
  name: string | null
  email: string | null
  /** Null when the member's app does not ask for a reason. */
  reason: RemovalReason | null
  note: string | null
}

/** A group photo someone in it asked to remove. Stays hidden until the team decides. */
export interface PhotoReview {
  id: string
  photo_id: string
  event_id: string
  event_name: string
  status: PhotoReviewStatus
  requests: RemovalRequest[]
  reviewed_by_email: string | null
  reviewed_at: string | null
  created_at: string
  /** Of the members asked about the photo. Only meaningful while pending. */
  people: number
  accepted: number
  refused: number
}

export interface PhotoReviewsPage {
  total: number
  items: PhotoReview[]
}

export type PhotoReviewAction = 'publish' | 'remove'
