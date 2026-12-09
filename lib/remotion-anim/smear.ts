import { interpolate } from 'remotion';

/**
 * 1-frame smear stretch along motion axis (acting QA R1).
 * Returns scaleX/scaleY for the smear frame only.
 */
export function smearStretch(
  frame: number,
  {
    hitAt,
    axis = 'x',
    amount = 0.22,
  }: { hitAt: number; axis?: 'x' | 'y'; amount?: number },
): { scaleX: number; scaleY: number; opacity: number } {
  if (frame !== hitAt && frame !== hitAt + 1) {
    return { scaleX: 1, scaleY: 1, opacity: 0 };
  }
  if (axis === 'x') {
    return { scaleX: 1 + amount, scaleY: 1 - amount * 0.45, opacity: 0.55 };
  }
  return { scaleX: 1 - amount * 0.45, scaleY: 1 + amount, opacity: 0.55 };
}

/**
 * Multiples ghost offsets for a swinging limb (optional second/third copy).
 */
export function smearGhosts(
  frame: number,
  hitAt: number,
  travel: number,
): number[] {
  if (frame < hitAt || frame > hitAt + 2) return [];
  const fade = interpolate(frame, [hitAt, hitAt + 2], [1, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  return [-travel * 0.35 * fade, -travel * 0.7 * fade];
}
