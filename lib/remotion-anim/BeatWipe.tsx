import React, { type ReactNode } from 'react';
import { AbsoluteFill, interpolate, useCurrentFrame } from 'remotion';
import type { CompiledBeat } from './useBeatActions';
import { beatAtFrame } from './beatClock';

type Props = {
  beats: CompiledBeat[];
  children: ReactNode;
  /** Wipe width in frames at beat boundaries when cam is wipe (or always if force). */
  width?: number;
  force?: boolean;
};

/**
 * Hard-edged horizontal wipe overlay at the start of wipe-cam beats.
 */
export const BeatWipe: React.FC<Props> = ({
  beats,
  children,
  width = 10,
  force = false,
}) => {
  const frame = useCurrentFrame();
  const beat = beatAtFrame(frame, beats);
  const wipe =
    beat &&
    (force || beat.cam === 'wipe') &&
    frame >= beat.from &&
    frame < beat.from + width;

  let cover = 0;
  if (wipe && beat) {
    cover = interpolate(frame, [beat.from, beat.from + width], [1, 0], {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
    });
  }

  return (
    <AbsoluteFill>
      {children}
      {cover > 0.01 ? (
        <div
          style={{
            position: 'absolute',
            inset: 0,
            background: '#0e0c0a',
            clipPath: `inset(0 ${ (1 - cover) * 100 }% 0 0)`,
            zIndex: 50,
            pointerEvents: 'none',
          }}
        />
      ) : null}
    </AbsoluteFill>
  );
};
