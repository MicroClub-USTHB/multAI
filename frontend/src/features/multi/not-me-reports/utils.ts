/** The match threshold of the photo worker (cosine distance). */
export const MATCH_THRESHOLD = 0.5;

/**
 * How sure the matching was of the match the member refused. A mistake made
 * close to the threshold says the threshold may be too loose; one made far
 * below it says the member's face or the photo is the problem.
 */
export function matchCloseness(distance: number | null): string {
  if (distance === null) return 'No face left to compare';
  if (distance >= MATCH_THRESHOLD * 0.9) return 'Borderline match';
  if (distance >= MATCH_THRESHOLD * 0.7) return 'Fairly close match';
  return 'Confident match';
}
