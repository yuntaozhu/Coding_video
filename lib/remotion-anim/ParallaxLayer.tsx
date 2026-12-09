import React from 'react';
import { useCurrentFrame } from 'remotion';
import { movingHold } from './roleMotion';

/**
 * Depth layer with optional creep + seeded idle. Do not wrap the whole stage
 * in one scale — wrap each narrative layer separately.
 */
export const ParallaxLayer: React.FC<{
  children: React.ReactNode;
  /** Relative motion strength 0–1 (bg small, fg larger) */
  depth?: number;
  /** Slow push during the beat */
  creep?: number;
  /** Idle drift seed */
  seed?: number;
  idle?: boolean;
  style?: React.CSSProperties;
  zIndex?: number;
}> = ({
  children,
  depth = 0.3,
  creep = 0,
  seed = 0,
  idle = true,
  style,
  zIndex,
}) => {
  const frame = useCurrentFrame();
  const hold = idle
    ? movingHold(frame, { amplitude: 0.006 + depth * 0.01, phase: seed })
    : { x: 0, y: 0, scale: 1 };
  const scale = 1 + creep * depth * 0.04;

  return (
    <div
      style={{
        position: 'absolute',
        inset: 0,
        zIndex,
        transform: `translate(${hold.x * depth}px, ${hold.y * depth}px) scale(${scale * hold.scale})`,
        transformOrigin: '50% 50%',
        ...style,
      }}
    >
      {children}
    </div>
  );
};
