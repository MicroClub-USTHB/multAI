import type { EventProcessing, ProcessingProgress } from './types';

export type Phase = 'importing' | 'analysing' | 'stalled' | 'queued' | 'done';

/** What an event is waiting for, in the order a staff member cares about. */
export function eventPhase(event: EventProcessing, rate: number): Phase {
  if (event.to_import > 0) return 'importing';
  if (event.waiting === 0) return 'done';
  if (event.is_analysing) return 'analysing';
  // Nothing analysed lately anywhere: the worker is down or stuck.
  if (rate === 0) return 'stalled';
  return 'queued';
}

export function overallPhase(progress: ProcessingProgress): Phase {
  const { totals, rate_per_minute: rate } = progress;
  if (totals.waiting === 0) return totals.to_import > 0 ? 'importing' : 'done';
  return rate > 0 ? 'analysing' : 'stalled';
}

/** Share of `part` in `whole`, as a 0-100 number; 100 when there is nothing to do. */
export function percent(part: number, whole: number): number {
  if (whole <= 0) return 100;
  return Math.min(100, Math.max(0, (part / whole) * 100));
}

/** "45 min", "7 h 20 min", "2 d 3 h"; under a minute is "under a minute". */
export function formatDuration(minutes: number): string {
  if (minutes < 1) return 'under a minute';
  const total = Math.round(minutes);
  const days = Math.floor(total / 1440);
  const hours = Math.floor((total % 1440) / 60);
  const mins = total % 60;
  if (days > 0) return hours > 0 ? `${days} d ${hours} h` : `${days} d`;
  if (hours > 0) return mins > 0 ? `${hours} h ${mins} min` : `${hours} h`;
  return `${mins} min`;
}

/** The local time the work should be done: "23:40", or "tomorrow 01:10". */
export function formatFinishTime(
  from: Date,
  minutes: number,
  now: Date = new Date(),
): string {
  const finish = new Date(from.getTime() + minutes * 60_000);
  const time = finish.toLocaleTimeString(undefined, {
    hour: 'numeric',
    minute: '2-digit',
  });
  const dayDiff = Math.round(
    (startOfDay(finish).getTime() - startOfDay(now).getTime()) / 86_400_000,
  );
  if (dayDiff <= 0) return time;
  if (dayDiff === 1) return `tomorrow ${time}`;
  return `${finish.toLocaleDateString(undefined, { weekday: 'short' })} ${time}`;
}

function startOfDay(date: Date): Date {
  const copy = new Date(date);
  copy.setHours(0, 0, 0, 0);
  return copy;
}

/** "just now", "40 s ago", "3 min ago". */
export function formatAgo(from: number, now: number = Date.now()): string {
  const seconds = Math.max(0, Math.round((now - from) / 1000));
  if (seconds < 5) return 'just now';
  if (seconds < 60) return `${seconds} s ago`;
  return `${Math.round(seconds / 60)} min ago`;
}

export const formatCount = (value: number) => value.toLocaleString();
