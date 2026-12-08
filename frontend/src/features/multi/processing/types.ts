/** GET /staff/processing: where imported photos are in the face analysis. */
export interface EventProcessing {
  event_id: string;
  name: string;
  imported: number;
  to_import: number;
  rejected: number;
  to_analyse: number;
  analysed: number;
  waiting: number;
  failed: number;
  faces: number;
  analysed_last_10_min: number;
  last_analysed_at: string | null;
  is_analysing: boolean;
}

export interface ProcessingTotals {
  imported: number;
  to_import: number;
  to_analyse: number;
  analysed: number;
  waiting: number;
  failed: number;
  faces: number;
}

export interface ProcessingProgress {
  events: EventProcessing[];
  totals: ProcessingTotals;
  rate_per_minute: number;
  /** null: photos are waiting but none was analysed in the last ten minutes. */
  remaining_minutes: number | null;
  import_requests_awaiting_review: number;
  generated_at: string;
}
