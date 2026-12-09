import { interpolate, Easing } from 'remotion';

export type LookOffset = { x: number; y: number };

/**
 * Head / eye look offset in px. Ease toward a target, hold, then ease back.
 * Use for "notice the prop" before contact (staging-camera: lead with the eyes).
 */
export function lookAt(
  frame: number,
  {
    from,
    holdUntil,
    backBy,
    target,
    rest = { x: 0, y: 0 },
  }: {
    from: number;
    holdUntil: number;
    backBy: number;
    target: LookOffset;
    rest?: LookOffset;
  },
): LookOffset {
  if (frame < from) return rest;
  if (frame < holdUntil) {
    const t = interpolate(frame, [from, Math.min(from + 8, holdUntil)], [0, 1], {
      easing: Easing.out(Easing.cubic),
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
    });
    return {
      x: rest.x + (target.x - rest.x) * t,
      y: rest.y + (target.y - rest.y) * t,
    };
  }
  if (frame < backBy) {
    const t = interpolate(frame, [holdUntil, backBy], [0, 1], {
      easing: Easing.inOut(Easing.quad),
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
    });
    return {
      x: target.x + (rest.x - target.x) * t,
      y: target.y + (rest.y - target.y) * t,
    };
  }
  return rest;
}

/** Continuous micro-saccade (seeded by phase) so stares never freeze. */
export function lookIdle(
  frame: number,
  {
    amp = 1.2,
    period = 37,
    phase = 0,
  }: { amp?: number; period?: number; phase?: number } = {},
): LookOffset {
  const t = frame + phase;
  return {
    x: Math.sin(t / period) * amp,
    y: Math.cos(t / (period * 1.3)) * amp * 0.55,
  };
}
