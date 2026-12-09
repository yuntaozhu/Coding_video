import React, { type ReactNode } from 'react';
import { AbsoluteFill, interpolate, useCurrentFrame } from 'remotion';

type Props = {
  children: ReactNode;
  /** Frame of impact (composition-local). */
  hitAt: number;
  /** Decay length in frames. */
  duration?: number;
  /** Max pixel kick on X. */
  amp?: number;
  style?: React.CSSProperties;
};

/**
 * Decaying horizontal shake after a hit. Wrap the stage or the hit prop.
 */
export const HitShake: React.FC<Props> = ({
  children,
  hitAt,
  duration = 14,
  amp = 6,
  style,
}) => {
  const frame = useCurrentFrame();
  let tx = 0;
  if (frame >= hitAt && frame < hitAt + duration) {
    const u = (frame - hitAt) / duration;
    const decay = 1 - u;
    const wobble = Math.sin((frame - hitAt) * 1.8) * amp * decay;
    tx = wobble;
    // Soft settle to 0 at the end
    tx *= interpolate(frame, [hitAt + duration - 3, hitAt + duration], [1, 0], {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
    });
  }
  return (
    <AbsoluteFill style={{ ...style, transform: `translateX(${tx}px)` }}>
      {children}
    </AbsoluteFill>
  );
};
