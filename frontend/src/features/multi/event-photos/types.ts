export interface EventPhoto {
  id: string;
  visibility: string;
  status: string;
  face_count: number;
  needs_look: boolean;
  day_number: number | null;
  taken_at: string | null;
  created_at: string;
}

export interface EventPhotosPage {
  total: number;
  needs_look_total: number;
  items: EventPhoto[];
}
