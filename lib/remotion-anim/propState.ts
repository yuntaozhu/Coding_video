/**
 * Small prop FSM (idle → armed → airborne → impact → settled → locked).
 */

export type PropState =
  | 'idle'
  | 'armed'
  | 'airborne'
  | 'impact'
  | 'settled'
  | 'locked';

export type PropEvent = {
  at: number;
  dur?: number;
  pose?: string;
  kind?: string;
};

const POSE_STATE: Record<string, PropState> = {
  wag_ok: 'idle',
  fail_wind: 'armed',
  windup: 'armed',
  fall: 'airborne',
  lock: 'locked',
  stick: 'locked',
  settled: 'settled',
};

export function propStateFromPose(pose: string | undefined): PropState | null {
  if (!pose) return null;
  return POSE_STATE[pose] ?? null;
}

/**
 * Resolve state at local frame from compiled actions (prop/token targets).
 */
export function propStateAt(
  localFrame: number,
  events: PropEvent[],
): { state: PropState; t: number; pose: string } {
  const sorted = [...events].sort((a, b) => a.at - b.at);
  let state: PropState = 'idle';
  let pose = '';
  let t = 0;
  for (const ev of sorted) {
    const dur = Math.max(1, ev.dur ?? 1);
    if (localFrame < ev.at) break;
    if (ev.kind === 'impact' && localFrame < ev.at + Math.max(3, dur)) {
      state = 'impact';
      pose = ev.pose ?? pose;
      t = (localFrame - ev.at) / Math.max(3, dur);
      continue;
    }
    const mapped = propStateFromPose(ev.pose);
    if (mapped) {
      state = mapped;
      pose = ev.pose ?? pose;
      t = Math.min(1, (localFrame - ev.at) / dur);
      if (mapped === 'airborne' && localFrame >= ev.at + dur) {
        state = 'settled';
        t = 1;
      }
    }
  }
  return { state, t, pose };
}
