export type PhotoReviewStatus = 'pending' | 'approved' | 'rejected'

/** A group photo someone in it refused. Stays hidden until the team decides. */
export interface PhotoReview {
  id: string
  photo_id: string
  event_id: string
  event_name: string
  status: PhotoReviewStatus
  requested_by_name: string | null
  requested_by_email: string | null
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
