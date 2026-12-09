import { Easing, interpolate } from 'remotion';

export type RoleTier = 'primary' | 'secondary' | 'tertiary';

const TIERS: Record<
  RoleTier,
  { travel: number; fromScale: number; stagger: number }
> = {
  primary: { travel: 78, fromScale: 0.86, stagger: 0 },
  secondary: { travel: 56, fromScale: 0.9, stagger: 10 },
  tertiary: { travel: 36, fromScale: 0.95, stagger: 18 },
};

/**
 * Paper-cutout style enter: rise + scale by narrative role.
 * localFrame is beat-local; apply stagger via role.
 */
export function roleEnter(
  localFrame: number,
  role: RoleTier,
  duration = 18,
): { y: number; scale: number; opacity: number } {
  const { travel, fromScale, stagger } = TIERS[role];
  const t = localFrame - stagger;
  const p = interpolate(t, [0, duration], [0, 1], {
    easing: Easing.out(Easing.poly(4)),
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  return {
    y: (1 - p) * travel,
    scale: fromScale + (1 - fromScale) * p,
    opacity: interpolate(t, [0, 8], [0, 1], {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
    }),
  };
}

/** 1–2% drift so holds never look dead (acting QA A3). */
export function movingHold(
  frame: number,
  {
    amplitude = 0.012,
    period = 48,
    phase = 0,
  }: { amplitude?: number; period?: number; phase?: number } = {},
): { x: number; y: number; scale: number } {
  const a = Math.sin((frame + phase) / period) * amplitude;
  const b = Math.cos((frame + phase * 1.3) / (period * 1.1)) * amplitude;
  return {
    x: a * 40,
    y: b * 28,
    scale: 1 + a * 0.35,
  };
}
