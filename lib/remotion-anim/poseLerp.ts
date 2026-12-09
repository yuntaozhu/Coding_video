import { interpolate, Easing } from 'remotion';

export type JointPose = {
  x?: number;
  y?: number;
  rot?: number;
  scaleX?: number;
  scaleY?: number;
};

export type PoseMap = Record<string, JointPose>;

function lerp(a: number, b: number, t: number): number {
  return a + (b - a) * t;
}

function lerpJoint(a: JointPose = {}, b: JointPose = {}, t: number): JointPose {
  const keys = new Set([
    ...Object.keys(a),
    ...Object.keys(b),
  ]) as Set<keyof JointPose>;
  const out: JointPose = {};
  for (const k of keys) {
    const av = a[k] ?? (k.startsWith('scale') ? 1 : 0);
    const bv = b[k] ?? (k.startsWith('scale') ? 1 : 0);
    out[k] = lerp(av as number, bv as number, t);
  }
  return out;
}

/**
 * Interpolate named poses from a pose_library-shaped map.
 * `frame` is local to the transition window [from, to].
 */
export function poseLerp(
  frame: number,
  fromPose: PoseMap,
  toPose: PoseMap,
  {
    from = 0,
    to = 12,
    easing = Easing.inOut(Easing.cubic),
  }: {
    from?: number;
    to?: number;
    easing?: (t: number) => number;
  } = {},
): PoseMap {
  const t = interpolate(frame, [from, to], [0, 1], {
    easing,
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  const ids = new Set([...Object.keys(fromPose), ...Object.keys(toPose)]);
  const out: PoseMap = {};
  for (const id of ids) {
    out[id] = lerpJoint(fromPose[id], toPose[id], t);
  }
  return out;
}

/** CSS transform string for a single joint pose. */
export function jointTransform(pose: JointPose = {}): string {
  const x = pose.x ?? 0;
  const y = pose.y ?? 0;
  const rot = pose.rot ?? 0;
  const sx = pose.scaleX ?? 1;
  const sy = pose.scaleY ?? 1;
  return `translate(${x}px, ${y}px) rotate(${rot}deg) scale(${sx}, ${sy})`;
}
