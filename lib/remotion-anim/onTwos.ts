/**
 * Quantize a composition frame onto twos or threes for character layers.
 * Camera should keep using the raw frame for smooth moves (animeStudio pattern).
 */
export function onTwos(frame: number, step = 2): number {
  const s = Math.max(1, Math.floor(step));
  return Math.floor(frame / s) * s;
}

export function onThrees(frame: number): number {
  return onTwos(frame, 3);
}

/** True on the held frame of a twos cycle (useful for line boil). */
export function isHoldFrame(frame: number, step = 2): boolean {
  return frame % Math.max(1, Math.floor(step)) === 0;
}
