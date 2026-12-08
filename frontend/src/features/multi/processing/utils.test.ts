import { describe, expect, it } from 'vitest';

import type { EventProcessing, ProcessingProgress } from './types';

import {
  eventPhase,
  formatAgo,
  formatDuration,
  formatFinishTime,
  overallPhase,
  percent,
} from './utils';

const event = (overrides: Partial<EventProcessing> = {}): EventProcessing => ({
  event_id: 'e',
  name: 'Event',
  imported: 100,
  to_import: 0,
  rejected: 0,
  to_analyse: 100,
  analysed: 0,
  waiting: 100,
  failed: 0,
  faces: 0,
  analysed_last_10_min: 0,
  last_analysed_at: null,
  is_analysing: false,
  ...overrides,
});

const progress = (
  overrides: Partial<ProcessingProgress> = {},
): ProcessingProgress => ({
  events: [],
  totals: {
    imported: 100,
    to_import: 0,
    to_analyse: 100,
    analysed: 40,
    waiting: 60,
    failed: 0,
    faces: 80,
  },
  rate_per_minute: 15,
  remaining_minutes: 4,
  import_requests_awaiting_review: 0,
  generated_at: '2026-12-06T14:00:00Z',
  ...overrides,
});

describe('eventPhase', () => {
  it('puts an import still copying first', () => {
    expect(eventPhase(event({ to_import: 5, is_analysing: true }), 15)).toBe(
      'importing',
    );
  });

  it('tells the event being analysed from those waiting their turn', () => {
    expect(eventPhase(event({ is_analysing: true }), 15)).toBe('analysing');
    expect(eventPhase(event(), 15)).toBe('queued');
  });

  it('flags photos waiting while nothing moves', () => {
    expect(eventPhase(event(), 0)).toBe('stalled');
  });

  it('is done once nothing waits', () => {
    expect(eventPhase(event({ analysed: 100, waiting: 0 }), 0)).toBe('done');
  });
});

describe('overallPhase', () => {
  it('follows the rate while photos wait', () => {
    expect(overallPhase(progress())).toBe('analysing');
    expect(overallPhase(progress({ rate_per_minute: 0 }))).toBe('stalled');
  });

  it('is done when nothing waits or is being imported', () => {
    const totals = { ...progress().totals, waiting: 0, analysed: 100 };
    expect(overallPhase(progress({ totals }))).toBe('done');
    expect(
      overallPhase(progress({ totals: { ...totals, to_import: 3 } })),
    ).toBe('importing');
  });
});

describe('formatting', () => {
  it('keeps percentages within 0-100', () => {
    expect(percent(25, 100)).toBe(25);
    expect(percent(5, 0)).toBe(100);
    expect(percent(150, 100)).toBe(100);
  });

  it('writes durations the way people say them', () => {
    expect(formatDuration(0.4)).toBe('under a minute');
    expect(formatDuration(45)).toBe('45 min');
    expect(formatDuration(120)).toBe('2 h');
    expect(formatDuration(440)).toBe('7 h 20 min');
    expect(formatDuration(1500)).toBe('1 d 1 h');
  });

  it('says tomorrow when the work ends after midnight', () => {
    const now = new Date(2026, 11, 6, 22, 0);
    expect(formatFinishTime(now, 30, now)).not.toMatch(/tomorrow/);
    expect(formatFinishTime(now, 180, now)).toMatch(/^tomorrow /);
  });

  it('says how long ago the numbers were read', () => {
    expect(formatAgo(1000, 3000)).toBe('just now');
    expect(formatAgo(0, 40_000)).toBe('40 s ago');
    expect(formatAgo(0, 180_000)).toBe('3 min ago');
  });
});
