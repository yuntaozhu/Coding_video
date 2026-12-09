import { interpolate, Easing } from 'remotion';

/**
 * Wind-up then release: returns -1..0 during anticipation, 0..1 during action.
 * Useful for knock / jump / sneeze charge.
 */
export function anticipationRelease(
  frame: number,
  {
    windFrom,
    windTo,
    actionTo,
  }: { windFrom: number; windTo: number; actionTo: number },
): number {
  if (frame < windFrom) return 0;
  if (frame < windTo) {
    return interpolate(frame, [windFrom, windTo], [0, -1], {
      easing: Easing.in(Easing.quad),
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
    });
  }
  return interpolate(frame, [windTo, actionTo], [0, 1], {
    easing: Easing.out(Easing.poly(3)),
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
}

/** Squash Y / stretch X on impact peak (1 = rest). */
export function impactSquash(
  frame: number,
  hitAt: number,
  width = 10,
): { scaleX: number; scaleY: number } {
  const peak = interpolate(
    frame,
    [hitAt, hitAt + width * 0.4, hitAt + width],
    [0, 1, 0],
    { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' },
  );
  return {
    scaleX: 1 + peak * 0.12,
    scaleY: 1 - peak * 0.14,
  };
}
