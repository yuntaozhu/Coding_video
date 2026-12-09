import { interpolate, Easing } from 'remotion';

/**
 * Soft lag behind a lead value (hair, ears, shell lid) for follow-through.
 * `lead` is already computed for this frame; returns a delayed ease toward it.
 */
export function followThrough(
  frame: number,
  lead: number,
  {
    lag = 4,
    from = 0,
  }: { lag?: number; from?: number } = {},
): number {
  if (frame < from) return lead;
  // Approximate lag by sampling an eased catch-up window
  const catchStart = Math.max(from, frame - lag);
  const t = interpolate(frame, [catchStart, catchStart + lag], [0, 1], {
    easing: Easing.out(Easing.cubic),
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  // Without history buffer, bias toward lead with incomplete settle
  return lead * (0.55 + 0.45 * t);
}

/**
 * Overshoot past a settle value then ease back (settle after impact).
 */
export function overshootSettle(
  frame: number,
  {
    hitAt,
    settleBy,
    peak = 1.12,
    rest = 1,
  }: { hitAt: number; settleBy: number; peak?: number; rest?: number },
): number {
  if (frame < hitAt) return rest;
  const mid = hitAt + (settleBy - hitAt) * 0.35;
  if (frame < mid) {
    return interpolate(frame, [hitAt, mid], [rest, peak], {
      easing: Easing.out(Easing.quad),
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
    });
  }
  return interpolate(frame, [mid, settleBy], [peak, rest], {
    easing: Easing.inOut(Easing.cubic),
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
}
