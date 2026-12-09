import { interpolate, Easing } from 'remotion';

/**
 * Point along a quadratic arc (acting QA P3: avoid straight-line travel).
 * t 0..1 from start → end with mid bulge.
 */
export function arcPoint(
  t: number,
  start: { x: number; y: number },
  end: { x: number; y: number },
  bulge = 40,
): { x: number; y: number } {
  const u = Math.max(0, Math.min(1, t));
  const mid = {
    x: (start.x + end.x) / 2,
    y: Math.min(start.y, end.y) - Math.abs(bulge),
  };
  const omt = 1 - u;
  return {
    x: omt * omt * start.x + 2 * omt * u * mid.x + u * u * end.x,
    y: omt * omt * start.y + 2 * omt * u * mid.y + u * u * end.y,
  };
}

/** Frame-driven arc travel with ease. */
export function arcTravel(
  frame: number,
  {
    from,
    to,
    start,
    end,
    bulge = 48,
  }: {
    from: number;
    to: number;
    start: { x: number; y: number };
    end: { x: number; y: number };
    bulge?: number;
  },
): { x: number; y: number } {
  const t = interpolate(frame, [from, to], [0, 1], {
    easing: Easing.inOut(Easing.quad),
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  return arcPoint(t, start, end, bulge);
}
