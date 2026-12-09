import React, { type ReactNode } from 'react';
import { AbsoluteFill, Img, staticFile, useCurrentFrame } from 'remotion';
import { ParallaxLayer } from './ParallaxLayer';
import type { CompiledBeat } from './useBeatActions';
import { beatAtFrame } from './beatClock';

export type PlateLayer = {
  id: string;
  /** public/-relative path */
  src?: string;
  depth?: number;
  zIndex?: number;
  children?: ReactNode;
};

type Props = {
  beats: CompiledBeat[];
  /** plate id → layers; falls back to `default` */
  plates: Record<string, PlateLayer[]>;
  /** Soft crossfade length when plate id changes */
  fade?: number;
};

/**
 * Swap parallax plate stacks when beat.plate changes.
 */
export const PlateStack: React.FC<Props> = ({
  beats,
  plates,
  fade = 8,
}) => {
  const frame = useCurrentFrame();
  const beat = beatAtFrame(frame, beats);
  const plateId = (beat?.plate as string | undefined) || 'default';
  const layers = plates[plateId] || plates.default || [];

  // Find previous different plate for fade-out
  let prevPlateId: string | null = null;
  let boundary = beat?.from ?? 0;
  if (beat) {
    const idx = beats.findIndex((b) => b.id === beat.id);
    if (idx > 0) {
      const prev = beats[idx - 1];
      const prevId = (prev.plate as string | undefined) || 'default';
      if (prevId !== plateId) {
        prevPlateId = prevId;
        boundary = beat.from;
      }
    }
  }

  const inFade =
    prevPlateId && frame >= boundary && frame < boundary + fade
      ? (boundary + fade - frame) / fade
      : 0;

  const renderStack = (id: string, opacity: number) => {
    const stack = plates[id] || [];
    return (
      <AbsoluteFill style={{ opacity }}>
        {stack.map((layer, i) => {
          const src = layer.src
            ? staticFile(layer.src.replace(/^public\//, ''))
            : null;
          return (
            <ParallaxLayer
              key={`${id}-${layer.id}`}
              depth={layer.depth ?? 0.2 + i * 0.15}
              seed={i * 17}
              zIndex={layer.zIndex ?? i + 1}
              creep={0.002}
            >
              {src ? (
                <Img
                  src={src}
                  style={{ width: '100%', height: '100%', objectFit: 'cover' }}
                />
              ) : (
                layer.children ?? null
              )}
            </ParallaxLayer>
          );
        })}
      </AbsoluteFill>
    );
  };

  return (
    <AbsoluteFill>
      {prevPlateId && inFade > 0 ? renderStack(prevPlateId, inFade) : null}
      {renderStack(plateId, 1)}
    </AbsoluteFill>
  );
};
