/**
 * Seeded outline wobble (pencil boil). Deterministic; use onTwos frame for classic feel.
 */
export function lineBoil(
  frame: number,
  {
    amp = 0.6,
    seed = 0,
  }: { amp?: number; seed?: number } = {},
): { x: number; y: number } {
  const t = frame + seed * 17;
  return {
    x: Math.sin(t * 1.7) * amp + Math.cos(t * 0.9) * amp * 0.35,
    y: Math.cos(t * 1.3) * amp * 0.7,
  };
}
