import type { MouthId } from './mouthFromText';

export type LipsyncCue = {
  at: number;
  dur: number;
  mouth: string;
  word?: string;
};

export type LipsyncBeat = {
  beat_id?: string;
  from: number;
  cues: LipsyncCue[];
};

/** Mouth id at absolute composition frame from lipsync_cues.json beats. */
export function mouthAtFrame(
  frame: number,
  beats: LipsyncBeat[] | undefined,
  fallback: MouthId | string = 'closed',
): string {
  if (!beats?.length) return fallback;
  for (const b of beats) {
    const base = b.from ?? 0;
    for (const c of b.cues || []) {
      const start = base + (c.at ?? 0);
      const end = start + Math.max(1, c.dur ?? 1);
      if (frame >= start && frame < end) {
        return c.mouth || fallback;
      }
    }
  }
  return fallback;
}
