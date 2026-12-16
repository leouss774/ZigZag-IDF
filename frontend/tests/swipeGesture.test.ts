import { SWIPE_THRESHOLD, exitVector, swipeActionFor } from '../src/screens/Swipe/swipeGesture';

test.each([
  [SWIPE_THRESHOLD, 0, 'positive'],
  [-SWIPE_THRESHOLD, 0, 'negative'],
  [0, -SWIPE_THRESHOLD, 'pass'],
  [SWIPE_THRESHOLD + 10, -SWIPE_THRESHOLD, 'positive'], // mostly sideways
  [30, -SWIPE_THRESHOLD - 50, 'pass'], // mostly upwards
  [SWIPE_THRESHOLD - 1, 0, null], // too short: spring back
  [0, SWIPE_THRESHOLD * 2, null], // down is not an action
])('dx=%p dy=%p gives %p', (dx, dy, expected) => {
  expect(swipeActionFor(dx, dy)).toBe(expected);
});

test('cards leave in the direction of the decision', () => {
  expect(exitVector('positive', 500)).toEqual({ x: 500, y: 0 });
  expect(exitVector('negative', 500)).toEqual({ x: -500, y: 0 });
  expect(exitVector('pass', 500)).toEqual({ x: 0, y: -500 });
});
