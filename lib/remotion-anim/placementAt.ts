import type { CompiledBeat } from './useBeatActions';

export type PlacementBeat = {
  beat_id: string;
  hero_xy: [number, number];
  buddy_xy: [number, number];
  prop_xy: [number, number];
  facing?: string;
  scale?: number;
  notes?: string;
};

export type PlacementDoc = {
  version?: string;
  fps?: number;
  approved?: boolean;
  beats: PlacementBeat[];
  grounds?: {
    tableTop?: number;
    sandY?: number;
    rugY?: number;
  };
};

export type SeatMarks = {
  /** Painted tabletop Y — DeskOccluder starts here */
  tableTop: number;
  /** Bay sand contact Y (feet / shadow) */
  sandY: number;
  rugY: number;
};

export const DEFAULT_SEATS: SeatMarks = {
  tableTop: 505,
  sandY: 920,
  rugY: 980,
};

/** Find placement row for the active compiled beat. */
export function placementForBeat(
  placement: PlacementDoc | null | undefined,
  beat: CompiledBeat | null | undefined,
): PlacementBeat | null {
  if (!placement?.beats?.length || !beat) return null;
  const hit = placement.beats.find((b) => b.beat_id === beat.id);
  return hit ?? placement.beats[0] ?? null;
}

/** Normalized xy → pixel left/top for a figure whose footprint is width×height. */
export function xyToBox(
  xy: [number, number],
  frameW: number,
  frameH: number,
  width: number,
  height: number,
): { left: number; top: number } {
  const cx = xy[0] * frameW;
  const cy = xy[1] * frameH;
  return {
    left: Math.round(cx - width / 2),
    top: Math.round(cy - height),
  };
}

export function seatsFromPlacement(placement?: PlacementDoc | null): SeatMarks {
  const g = placement?.grounds;
  return {
    tableTop: g?.tableTop ?? DEFAULT_SEATS.tableTop,
    sandY: g?.sandY ?? DEFAULT_SEATS.sandY,
    rugY: g?.rugY ?? DEFAULT_SEATS.rugY,
  };
}

/** Ground kinds that use desk shelf occlusion. */
export function isDeskGround(ground?: string): boolean {
  if (!ground) return false;
  return /desk|shelf|chair|living/i.test(ground);
}

/** Ground kinds that plant feet on sand. */
export function isSandGround(ground?: string): boolean {
  if (!ground) return false;
  return /sand|bay|shore|beach/i.test(ground);
}
