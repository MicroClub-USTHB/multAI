/** A member said a photo the face matching gave them is not them. */
export type NotMeReport = {
  photo_id: string;
  event_id: string;
  event_name: string;
  member_name: string | null;
  /** `own`: a photo of them alone. `group`: a group photo they were asked about. */
  kind: 'own' | 'group';
  /** Cosine distance of the refused match: smaller is closer, 0.5 is the threshold. */
  distance: number | null;
  created_at: string;
};

export type NotMeReportsPage = {
  items: NotMeReport[];
  total: number;
};
