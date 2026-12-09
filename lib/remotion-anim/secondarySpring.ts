/**
 * Pure-function lag toward a lead value (stickman secondary / spring follow).
 * No mutable cache: reconstructs a simple exponential chase from frame index.
 */
export function secondarySpring(
  frame: number,
  lead: number,
  {
    lag = 5,
    from = 0,
    rest = 0,
    stiffness = 0.35,
  }: {
    lag?: number;
    from?: number;
    rest?: number;
    stiffness?: number;
  } = {},
): number {
  if (frame < from) return rest;
  // Approximate: blend rest→lead with lag delay and stiffness
  const delayed = Math.max(from, frame - lag);
  const progress = 1 - Math.pow(1 - Math.min(1, stiffness), Math.max(0, delayed - from));
  return rest + (lead - rest) * progress;
}

/** Apply secondarySpring per numeric key of a joint-like object. */
export function secondaryJoint(
  frame: number,
  lead: Record<string, number>,
  opts?: { lag?: number; from?: number; stiffness?: number },
): Record<string, number> {
  const out: Record<string, number> = {};
  for (const [k, v] of Object.entries(lead)) {
    out[k] = secondarySpring(frame, v, opts);
  }
  return out;
}
