import { interpolate } from 'remotion';

/**
 * Odd-rule gravity spacing (1,3,5,7…) for falls (acting QA P3 / physics notes).
 * Returns Y offset from rest; peak at the last step.
 */
export function oddRuleDrop(
  frame: number,
  {
    from,
    steps = 5,
    stepFrames = 3,
    unit = 10,
  }: { from: number; steps?: number; stepFrames?: number; unit?: number } = {
    from: 0,
  },
): number {
  if (frame < from) return 0;
  let y = 0;
  let t = from;
  for (let i = 0; i < steps; i++) {
    const odd = 2 * i + 1;
    const seg = stepFrames;
    if (frame < t + seg) {
      const p = interpolate(frame, [t, t + seg], [0, 1], {
        extrapolateLeft: 'clamp',
        extrapolateRight: 'clamp',
      });
      return y + odd * unit * p;
    }
    y += odd * unit;
    t += seg;
  }
  return y;
}
