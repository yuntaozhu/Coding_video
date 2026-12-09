export type BeatSpan = { id: string; from: number; dur: number };

/** Which beat owns this composition frame. */
export function beatAtFrame<T extends BeatSpan>(
  frame: number,
  beats: T[],
): T | undefined {
  return beats.find((b) => frame >= b.from && frame < b.from + b.dur);
}

export function localFrame(frame: number, beat: BeatSpan): number {
  return frame - beat.from;
}

/** True on the first frame of an action window. */
export function actionHits(
  local: number,
  action: { at: number; dur: number },
): boolean {
  return local >= action.at && local < action.at + Math.max(action.dur, 1);
}

export function actionProgress(
  local: number,
  action: { at: number; dur: number },
): number {
  if (action.dur <= 0) return local >= action.at ? 1 : 0;
  if (local < action.at) return 0;
  if (local >= action.at + action.dur) return 1;
  return (local - action.at) / action.dur;
}
