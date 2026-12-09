import { interpolate } from 'remotion';

/**
 * Soft chest / body breath cycle. Returns scaleY ≈ 1 ± amp (acting QA A4: alive every second).
 * Keep amp ≤ 0.012 on heroes so it never reads as squash.
 */
export function breathScale(
  frame: number,
  {
    period = 48,
    phase = 0,
    amp = 0.01,
  }: { period?: number; phase?: number; amp?: number } = {},
): { scaleX: number; scaleY: number } {
  const t = ((frame + phase) % period + period) % period;
  const wave = Math.sin((t / period) * Math.PI * 2);
  const scaleY = 1 + wave * amp;
  const scaleX = 1 - wave * amp * 0.35;
  return { scaleX, scaleY };
}

/** 0–1 inhale envelope for FX (dust puff, nostril flare). */
export function breathAmount(
  frame: number,
  {
    period = 48,
    phase = 0,
  }: { period?: number; phase?: number } = {},
): number {
  const t = ((frame + phase) % period + period) % period;
  return interpolate(Math.sin((t / period) * Math.PI * 2), [-1, 1], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
}
