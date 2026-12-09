/**
 * Safe hit-flash envelope. Never use interpolate([hit, hit+n], [1, 0]) with
 * extrapolateLeft: clamp — Remotion clamps to the FIRST output (1) for all
 * frames before hit, washing the whole shot.
 */
import { interpolate } from 'remotion';

/** Returns 1→0 over `width` frames starting at `hitAt`; 0 before the hit. */
export function hitFlashAmount(
  frame: number,
  hitAt: number,
  width = 5,
  peak = 1,
): number {
  if (frame < hitAt || width <= 0) return 0;
  return interpolate(frame, [hitAt, hitAt + width], [peak, 0], {
    extrapolateRight: 'clamp',
  });
}

/** Soft hard-edge wipe: 0 → peak → 0. Opaque for ~rise frames only. */
export function actWipeCover(
  frame: number,
  hitAt: number,
  { rise = 4, fall = 8, peak = 1 }: { rise?: number; fall?: number; peak?: number } = {},
): number {
  if (frame < hitAt) return 0;
  if (frame < hitAt + rise) {
    return interpolate(frame, [hitAt, hitAt + rise], [0, peak]);
  }
  if (frame < hitAt + rise + fall) {
    return interpolate(frame, [hitAt + rise, hitAt + rise + fall], [peak, 0]);
  }
  return 0;
}
