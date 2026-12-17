import { describe, expect, it } from 'vitest';

import { matchCloseness } from './utils';

describe('matchCloseness', () => {
  it('says how sure the refused match was', () => {
    expect(matchCloseness(0.48)).toBe('Borderline match');
    expect(matchCloseness(0.4)).toBe('Fairly close match');
    expect(matchCloseness(0.2)).toBe('Confident match');
    expect(matchCloseness(null)).toBe('No face left to compare');
  });
});
