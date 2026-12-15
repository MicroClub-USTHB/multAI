/** A photo that failed every face-matching retry, waiting for a team lead. */
export type PhotoFailure = {
  id: string
  photo_id: string
  event_id: string
  event_name: string
  error: string
  attempts: number
  created_at: string
}

export type PhotoFailuresPage = {
  items: PhotoFailure[]
  total: number
}

export type PhotoFailureAction = 'retry' | 'remove'
