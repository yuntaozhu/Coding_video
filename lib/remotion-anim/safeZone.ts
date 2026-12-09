/** Dual-aspect safe zones (toonflow-inspired). Coords are normalized 0–1. */

export type AspectKind = '16x9' | '9x16';

export type SafeInsets = {
  left: number;
  right: number;
  top: number;
  bottom: number;
};

const INSETS: Record<AspectKind, SafeInsets> = {
  '16x9': { left: 0.06, right: 0.06, top: 0.08, bottom: 0.12 },
  /** Keep hero inside center crop when mastering 16:9 for Shorts */
  '9x16': { left: 0.28, right: 0.28, top: 0.1, bottom: 0.18 },
};

export function safeZoneInsets(aspect: AspectKind = '16x9'): SafeInsets {
  return { ...INSETS[aspect] };
}

export function inSafeZone(
  xy: [number, number] | number[],
  aspect: AspectKind = '9x16',
): boolean {
  if (!xy || xy.length < 2) return false;
  const [x, y] = [Number(xy[0]), Number(xy[1])];
  const i = INSETS[aspect];
  return (
    x >= i.left &&
    x <= 1 - i.right &&
    y >= i.top &&
    y <= 1 - i.bottom
  );
}

/** Clamp a point into the safe rectangle. */
export function clampToSafeZone(
  xy: [number, number],
  aspect: AspectKind = '9x16',
): [number, number] {
  const i = INSETS[aspect];
  return [
    Math.max(i.left, Math.min(1 - i.right, xy[0])),
    Math.max(i.top, Math.min(1 - i.bottom, xy[1])),
  ];
}
