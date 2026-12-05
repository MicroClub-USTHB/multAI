import { describe, expect, it } from 'vitest'

import {
  dateTile,
  eventPhase,
  extractEventCode,
  formatEventDate,
  type MemberEvent,
  splitEvents,
} from './api'

const event = (over: Partial<MemberEvent>): MemberEvent => ({
  end_date: null,
  event_date: '2026-12-05T10:00:00',
  id: over.name ?? 'e',
  joined_at: '2026-12-01T10:00:00',
  name: 'Event',
  status: 'scheduled',
  ...over,
})

describe('extractEventCode', () => {
  it('keeps a bare code as is (codes are case-sensitive)', () => {
    expect(extractEventCode('  aB3_x-9Qz1k \n')).toBe('aB3_x-9Qz1k')
  })

  it('reads the code from a link', () => {
    expect(extractEventCode('https://multai.app/join?code=aB3_x')).toBe('aB3_x')
    expect(extractEventCode('https://multai.app/join?event_code=aB3_x')).toBe('aB3_x')
    expect(extractEventCode('https://multai.app/join/aB3_x/')).toBe('aB3_x')
  })
})

describe('eventPhase', () => {
  const now = new Date('2026-12-05T15:00:00')

  it('treats a one-day event as live all day', () => {
    expect(eventPhase(event({}), now)).toBe('live')
    expect(eventPhase(event({}), new Date('2026-12-06T00:30:00'))).toBe('past')
  })

  it('uses the end date when there is one', () => {
    const multiDay = event({ end_date: '2026-12-07T18:00:00', event_date: '2026-12-04T09:00:00' })
    expect(eventPhase(multiDay, now)).toBe('live')
    expect(eventPhase(event({ event_date: '2026-12-10T09:00:00' }), now)).toBe('upcoming')
  })

  it('reports archived events whatever their dates', () => {
    expect(eventPhase(event({ status: 'archived' }), now)).toBe('archived')
  })
})

describe('splitEvents', () => {
  it('puts archived apart and orders live, upcoming (soonest first), past (latest first)', () => {
    const now = new Date('2026-12-05T15:00:00')
    const { active, archived } = splitEvents(
      [
        event({ event_date: '2026-11-01T10:00:00', name: 'old' }),
        event({ event_date: '2026-12-20T10:00:00', name: 'later' }),
        event({ name: 'today' }),
        event({ event_date: '2026-12-08T10:00:00', name: 'soon' }),
        event({ event_date: '2026-11-20T10:00:00', name: 'recent' }),
        event({ name: 'gone', status: 'archived' }),
      ],
      now,
    )
    expect(active.map((e) => e.name)).toEqual(['today', 'soon', 'later', 'recent', 'old'])
    expect(archived.map((e) => e.name)).toEqual(['gone'])
  })
})

describe('dates', () => {
  it('formats a single day and a range', () => {
    expect(formatEventDate(event({}))).toBe('Dec 5, 2026')
    expect(
      formatEventDate(
        event({ end_date: '2026-12-07T10:00:00', event_date: '2026-12-05T10:00:00' }),
      ),
    ).toMatch(/^Dec 5\s*–\s*7, 2026$/)
  })

  it('builds the calendar tile', () => {
    expect(dateTile('2026-12-05T10:00:00')).toEqual({ day: '5', month: 'DEC' })
  })
})
