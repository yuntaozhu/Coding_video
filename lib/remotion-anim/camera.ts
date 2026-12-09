/**
 * Camera punch / impact kick helpers for 2D Remotion stages.
 * Kick pattern adapted from common Remotion shorts practice:
 * flip sign each frame, decay ~7f (see cartoon-story-craft sources).
 */
import type { CSSProperties } from 'react';
import { interpolate } from 'remotion';

/** 0–1 punch envelope for scale zoom on impact. */
export function cameraPunch(
  frame: number,
  hitAt: number,
  width = 12,
): number {
  return interpolate(
    frame,
    [hitAt, hitAt + width * 0.35, hitAt + width],
    [0, 1, 0],
    { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' },
  );
}

/** Alternating shake that decays after hitAt. */
export function cameraKick(
  frame: number,
  hitAt: number,
  {
    duration = 7,
    amplitude = 10,
  }: { duration?: number; amplitude?: number } = {},
): { x: number; y: number } {
  if (frame < hitAt || frame >= hitAt + duration) {
    return { x: 0, y: 0 };
  }
  const t = frame - hitAt;
  const decay = 1 - t / duration;
  const sign = t % 2 === 0 ? 1 : -1;
  return {
    x: sign * amplitude * decay,
    y: sign * amplitude * 0.45 * decay,
  };
}

/** Slow push-in during a hold (fractional scale growth per frame). */
export function holdCreep(
  frame: number,
  from: number,
  rate = 0.0025,
  max = 0.06,
): number {
  if (frame < from) return 0;
  return Math.min(max, (frame - from) * rate);
}

export function cameraTransform(opts: {
  punch?: number;
  kick?: { x: number; y: number };
  creep?: number;
  origin?: string;
}): CSSProperties {
  const punch = opts.punch ?? 0;
  const creep = opts.creep ?? 0;
  const kick = opts.kick ?? { x: 0, y: 0 };
  const scale = 1 + punch * 0.045 + creep;
  return {
    transform: `translate(${kick.x}px, ${kick.y}px) scale(${scale})`,
    transformOrigin: opts.origin ?? '50% 45%',
  };
}
