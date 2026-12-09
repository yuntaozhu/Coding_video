import React from 'react';
import { AbsoluteFill, Img, interpolate, staticFile, useCurrentFrame } from 'remotion';
import type { CompiledBeat } from './useBeatActions';
import { beatActionState } from './useBeatActions';
import { mouthAtFrame, type LipsyncBeat } from './lipsyncClock';

export type MouthShapes = Record<string, { description?: string; asset?: string }>;
export type Expressions = Record<
  string,
  { brows?: number; mouth?: string; description?: string }
>;

type Props = {
  beats?: CompiledBeat[];
  expressions?: Expressions;
  mouthShapes?: MouthShapes;
  /** From artifacts/cartoon/lipsync_cues.json → beats */
  lipsyncBeats?: LipsyncBeat[];
  /** Force expression id */
  expressionId?: string;
  /** Force mouth id */
  mouthId?: string;
  x?: number;
  y?: number;
  width?: number;
  height?: number;
};

const POSE_TO_EXPR: Record<string, string> = {
  idle: 'calm',
  surprise: 'surprise',
  sneeze_wind: 'windup',
  windup: 'windup',
  proud: 'proud',
  notice: 'curious',
  notice_shell: 'curious',
  notice_joint: 'curious',
};

/**
 * Expression / mouth overlay: pose → expr; lipsync cues override mouth when present.
 */
export const ExpressionLayer: React.FC<Props> = ({
  beats,
  expressions = {},
  mouthShapes = {},
  lipsyncBeats,
  expressionId,
  mouthId,
  x = 0,
  y = 0,
  width = 280,
  height = 360,
}) => {
  const frame = useCurrentFrame();
  let exprKey = expressionId ?? 'calm';
  let mouthKey = mouthId ?? 'closed';

  if (!expressionId && beats?.length) {
    const state = beatActionState(frame, beats);
    const posed = [...state.active].reverse().find((a) => a.pose);
    if (posed?.pose) {
      exprKey = POSE_TO_EXPR[posed.pose] ?? posed.pose;
    }
  }

  const expr = expressions[exprKey] ?? {};
  if (!mouthId) {
    mouthKey = mouthAtFrame(frame, lipsyncBeats, expr.mouth ?? mouthKey);
  }
  const mouth = mouthShapes[mouthKey];
  const brows = expr.brows ?? 0;

  const browY = interpolate(brows, [0, 1], [0, -6], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  return (
    <AbsoluteFill
      style={{
        left: x,
        top: y,
        width,
        height,
        right: 'auto',
        bottom: 'auto',
        pointerEvents: 'none',
        zIndex: 36,
      }}
    >
      <div
        style={{
          position: 'absolute',
          left: '22%',
          right: '22%',
          top: '16%',
          height: 4,
          background: 'rgba(40,30,20,0.55)',
          borderRadius: 2,
          transform: `translateY(${browY}px)`,
        }}
      />
      {mouth?.asset ? (
        <Img
          src={staticFile(mouth.asset.replace(/^public\//, ''))}
          style={{
            position: 'absolute',
            left: '35%',
            width: '30%',
            top: '48%',
            objectFit: 'contain',
          }}
        />
      ) : (
        <div
          style={{
            position: 'absolute',
            left: '40%',
            width: '20%',
            top: mouthKey === 'wide' ? '46%' : '50%',
            height: mouthKey === 'wide' ? 14 : mouthKey === 'small_o' ? 10 : 4,
            borderRadius: mouthKey === 'closed' || mouthKey === 'smile' ? 2 : 8,
            background:
              mouthKey === 'smile'
                ? 'transparent'
                : 'rgba(40,30,20,0.7)',
            borderBottom:
              mouthKey === 'smile' ? '3px solid rgba(40,30,20,0.7)' : undefined,
          }}
        />
      )}
    </AbsoluteFill>
  );
};
