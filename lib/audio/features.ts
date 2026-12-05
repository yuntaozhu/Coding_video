/**
 * Read a baked mix. tools/audio_features.py writes artifacts/audio_features.json.
 * Pass null when that file was not generated. This module does not decode audio.
 */

export type BandEnergy = {
  low: number;
  mid: number;
  high: number;
};

export type AudioFeatures = {
  fps: number;
  frames: BandEnergy[];
  onsets_sec?: number[];
};

export const SILENT: BandEnergy = { low: 0, mid: 0, high: 0 };

function asNumber(value: unknown): number {
  const n = typeof value === "number" ? value : Number(value);
  if (!Number.isFinite(n)) {
    return 0;
  }
  return n;
}

/** Band energy for this frame. A missing file or a short array stays silent. */
export function energyAt(
  features: AudioFeatures | null | undefined,
  frame: number,
): BandEnergy {
  const row = features?.frames?.[frame];
  if (!row) {
    return SILENT;
  }
  return {
    low: asNumber(row.low),
    mid: asNumber(row.mid),
    high: asNumber(row.high),
  };
}
