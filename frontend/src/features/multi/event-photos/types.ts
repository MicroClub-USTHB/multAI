export interface EventPhoto {
  id: string
  visibility: string
  status: string
  face_count: number
  faces: { x1: number; y1: number; x2: number; y2: number }[]
  checks: number
  needs_look: boolean
  day_number: number | null
  taken_at: string | null
  created_at: string
}

export interface EventPhotosPage {
  total: number
  needs_look_total: number
  items: EventPhoto[]
}
