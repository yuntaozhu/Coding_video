/**
 * Map jump height (normalized 0..1 of character height) to ContactShadow.lift.
 * toonflow / shotcraft: shadow widens and fades as feet leave ground.
 */
export function jumpShadowLift(heightNorm: number): number {
  const h = Math.max(0, Math.min(1.5, heightNorm));
  // Soft knee so small hops still read
  return Math.max(0, Math.min(1, Math.pow(h, 0.85)));
}

/** Shadow width scale vs planted width. */
export function jumpShadowWidthScale(lift: number): number {
  const L = Math.max(0, Math.min(1, lift));
  return 1 + 0.7 * L;
}

/** Opacity multiplier vs planted opacity. */
export function jumpShadowOpacityScale(lift: number): number {
  const L = Math.max(0, Math.min(1, lift));
  return 1 - 0.55 * L;
}
