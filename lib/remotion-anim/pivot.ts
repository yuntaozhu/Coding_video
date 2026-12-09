/**
 * Convert a normalized pivot (0–1 inside the part box) to CSS transform-origin.
 */
export function pivotOrigin(
  pivot: [number, number] = [0.5, 0.5],
): string {
  const [x, y] = pivot;
  return `${x * 100}% ${y * 100}%`;
}

/**
 * Clamp a joint rotation to the rig_plan constraint range (degrees).
 */
export function clampJoint(
  deg: number,
  range: [number, number] = [-180, 180],
): number {
  const [lo, hi] = range;
  return Math.max(lo, Math.min(hi, deg));
}
