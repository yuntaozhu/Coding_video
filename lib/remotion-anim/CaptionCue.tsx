import React from 'react';
import { interpolate, useCurrentFrame } from 'remotion';
import type { CompiledBeat } from './useBeatActions';
import { beatActionState } from './useBeatActions';

type Props = {
  beats: CompiledBeat[];
  style?: React.CSSProperties;
};

/**
 * Shows beat.caption when caption_cue action is active (lagged after impact by compile).
 */
export const CaptionCue: React.FC<Props> = ({ beats, style }) => {
  const frame = useCurrentFrame();
  const { beat, active } = beatActionState(frame, beats);
  const cue = active.find((a) => a.kind === 'caption_cue');
  const text = beat?.caption?.trim();
  if (!cue || !text) return null;

  const local = frame - (beat?.from ?? 0);
  const opacity = interpolate(
    local,
    [cue.at, cue.at + 4, cue.at + Math.max(cue.dur, 20)],
    [0, 1, 1],
    { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' },
  );

  return (
    <div
      style={{
        position: 'absolute',
        left: '50%',
        bottom: 72,
        transform: 'translateX(-50%)',
        padding: '10px 18px',
        borderRadius: 10,
        background: 'rgba(20,18,16,0.78)',
        color: '#f2efe8',
        fontSize: 28,
        fontWeight: 600,
        letterSpacing: 0.2,
        opacity,
        zIndex: 40,
        pointerEvents: 'none',
        ...style,
      }}
    >
      {text}
    </div>
  );
};
