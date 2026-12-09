import type { BeatSpan } from './beatClock';
import { actionHits, beatAtFrame, localFrame } from './beatClock';

export type CompiledAction = {
  at: number;
  dur: number;
  kind: string;
  target?: string;
  pose?: string;
  fx?: string[];
  helpers?: string[];
};

export type CompiledBeat = BeatSpan & {
  actions?: CompiledAction[];
  interaction?: string;
  cam?: string;
  hero?: string;
  ground?: string;
  caption?: string;
  plate?: string;
};

export type BeatActionState = {
  beat: CompiledBeat | undefined;
  local: number;
  active: CompiledAction[];
  impact: CompiledAction | undefined;
  livingIdle: boolean;
};

/** Derive which compiled actions are live on this frame (for Remotion scenes). */
export function beatActionState(
  frame: number,
  beats: CompiledBeat[],
): BeatActionState {
  const beat = beatAtFrame(frame, beats);
  if (!beat) {
    return {
      beat: undefined,
      local: 0,
      active: [],
      impact: undefined,
      livingIdle: false,
    };
  }
  const local = localFrame(frame, beat);
  const actions = beat.actions ?? [];
  const active = actions.filter((a) => actionHits(local, a));
  return {
    beat,
    local,
    active,
    impact: active.find((a) => a.kind === 'impact'),
    livingIdle: active.some((a) => a.kind === 'living_idle'),
  };
}
