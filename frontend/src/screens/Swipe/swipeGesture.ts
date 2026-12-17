import type { SwipeAction } from '../../api/client';

/** Distance in pixels a card must travel before release counts as a decision. */
export const SWIPE_THRESHOLD = 120;

/**
 * Right = like, left = reject, up = pass (no preference signal).
 * Returns null when the card should spring back.
 */
export function swipeActionFor(dx: number, dy: number): SwipeAction | null {
  if (-dy >= SWIPE_THRESHOLD && -dy > Math.abs(dx)) return 'pass';
  if (dx >= SWIPE_THRESHOLD) return 'positive';
  if (dx <= -SWIPE_THRESHOLD) return 'negative';
  return null;
}

/** Where the card flies to once a decision is made. */
export function exitVector(action: SwipeAction, distance: number): { x: number; y: number } {
  if (action === 'positive') return { x: distance, y: 0 };
  if (action === 'negative') return { x: -distance, y: 0 };
  return { x: 0, y: -distance };
}
