/**
 * Keep apparent volume during squash/stretch (acting QA P2).
 * Given scale along the motion axis, return the perpendicular scale.
 */
export function volumeLockScale(
  scaleParallel: number,
  {
    min = 0.72,
    max = 1.35,
  }: { min?: number; max?: number } = {},
): { scaleX: number; scaleY: number } {
  const sp = Math.max(min, Math.min(max, scaleParallel));
  const perp = Math.max(min, Math.min(max, 1 / Math.sqrt(sp)));
  return { scaleX: sp, scaleY: perp };
}

/** Convenience when squash is vertical (land). */
export function squashY(amount: number): { scaleX: number; scaleY: number } {
  // amount 0 = rest, 1 = strong squash on Y
  const scaleY = 1 - amount * 0.18;
  return volumeLockScale(scaleY);
}
