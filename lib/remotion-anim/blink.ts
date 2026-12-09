import { interpolate } from 'remotion';

/**
 * Asymmetric blink envelope 0–1 (close fast, open slower). Acting QA A5.
 * Returns scaleY for lids (1 = open, ~0.08 = closed).
 */
export function blinkLid(
  frame: number,
  {
    every = 90,
    phase = 0,
    close = 3,
    hold = 1,
    open = 5,
  }: {
    every?: number;
    phase?: number;
    close?: number;
    hold?: number;
    open?: number;
  } = {},
): number {
  const cycle = every;
  const t = ((frame + phase) % cycle + cycle) % cycle;
  const closeEnd = close;
  const holdEnd = close + hold;
  const openEnd = holdEnd + open;
  if (t < closeEnd) {
    return interpolate(t, [0, closeEnd], [1, 0.08], {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
    });
  }
  if (t < holdEnd) return 0.08;
  if (t < openEnd) {
    return interpolate(t, [holdEnd, openEnd], [0.08, 1], {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
    });
  }
  return 1;
}
