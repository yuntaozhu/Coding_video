/**
 * Delivery composition bridge for kids-cartoon-short.
 * Consumes compiled BEATS + placement + optional Blender cast clips.
 * Projects copy-wire Root to this (or a thin wrapper).
 */
import React from 'react';
import { AbsoluteFill, useCurrentFrame } from 'remotion';
import { ActionStage } from './ActionStage';
import { BeatWipe } from './BeatWipe';
import { CaptionCue } from './CaptionCue';
import { DeskOccluder } from './DeskOccluder';
import { ExpressionLayer } from './ExpressionLayer';
import type { RigPlan } from './CutoutActor';
import type { Expressions, MouthShapes } from './ExpressionLayer';
import { GroundedCast, type CastClipMap } from './GroundedCast';
import type { LipsyncBeat } from './lipsyncClock';
import { PlateStack, type PlateLayer } from './PlateStack';
import {
  isDeskGround,
  placementForBeat,
  seatsFromPlacement,
  xyToBox,
  type PlacementDoc,
} from './placementAt';
import { PropActor } from './PropActor';
import { beatAtFrame } from './beatClock';
import type { CompiledBeat } from './useBeatActions';

export const CARTOON_FPS = 30;

export type CartoonFilmDeliveryProps = {
  beats: CompiledBeat[];
  placement?: PlacementDoc | null;
  plates?: Record<string, PlateLayer[]>;
  /** public/-relative living plate for DeskOccluder */
  livingPlateSrc?: string;
  /** public/-relative bay plate (used when beat.plate === bay) */
  bayPlateSrc?: string;
  clips?: CastClipMap;
  rig?: RigPlan;
  poses?: {
    expressions?: Expressions;
    mouth_shapes?: MouthShapes;
  };
  lipsyncBeats?: LipsyncBeat[];
  /** Drive ExpressionLayer from pose maps */
  useCutout?: boolean;
  propSrc?: string;
  background?: string;
};

function defaultPlates(
  living?: string,
  bay?: string,
): Record<string, PlateLayer[]> {
  const livingLayers: PlateLayer[] = living
    ? [{ id: 'living', src: living, depth: 0.12, zIndex: 1 }]
    : [
        {
          id: 'cream',
          depth: 0.1,
          zIndex: 1,
          children: (
            <AbsoluteFill style={{ backgroundColor: '#F2E6D4' }} />
          ),
        },
      ];
  const bayLayers: PlateLayer[] = bay
    ? [{ id: 'bay', src: bay, depth: 0.12, zIndex: 1 }]
    : [
        {
          id: 'bay-flat',
          depth: 0.1,
          zIndex: 1,
          children: (
            <AbsoluteFill style={{ backgroundColor: '#6BA3C4' }} />
          ),
        },
      ];
  return {
    default: livingLayers,
    living: livingLayers,
    living_desk: livingLayers,
    desk: livingLayers,
    bay: bayLayers,
    sand: bayLayers,
  };
}

export const CartoonFilmDelivery: React.FC<CartoonFilmDeliveryProps> = ({
  beats,
  placement,
  plates,
  livingPlateSrc,
  bayPlateSrc,
  clips,
  rig,
  poses,
  lipsyncBeats,
  useCutout = false,
  propSrc,
  background = '#F2E6D4',
}) => {
  const frame = useCurrentFrame();
  const beat = beatAtFrame(frame, beats);
  const seats = seatsFromPlacement(placement);
  const desk = isDeskGround(beat?.ground);
  const plateMap = plates ?? defaultPlates(livingPlateSrc, bayPlateSrc);
  const row = placementForBeat(placement, beat);
  const propXy = row?.prop_xy ?? ([0.62, 0.72] as [number, number]);
  const propBox = xyToBox(propXy, 1920, 1080, 140, 140);

  return (
    <AbsoluteFill style={{ backgroundColor: background }}>
      <BeatWipe beats={beats}>
        <ActionStage beats={beats}>
          <PlateStack beats={beats} plates={plateMap} />
          <GroundedCast beats={beats} placement={placement} clips={clips} />
          {useCutout && rig && poses ? (
            <ExpressionLayer
              beats={beats}
              expressions={poses.expressions}
              mouthShapes={poses.mouth_shapes}
              lipsyncBeats={lipsyncBeats}
              x={640}
              y={260}
              width={280}
              height={360}
            />
          ) : null}
          <PropActor
            beats={beats}
            src={propSrc}
            x={propBox.left}
            y={propBox.top}
            width={140}
            height={140}
          />
          {desk && livingPlateSrc ? (
            <DeskOccluder src={livingPlateSrc} tableTop={seats.tableTop} />
          ) : null}
          <CaptionCue beats={beats} />
        </ActionStage>
      </BeatWipe>
    </AbsoluteFill>
  );
};
