import React from 'react';
import { AbsoluteFill, Img, staticFile, useCurrentFrame } from 'remotion';
import { blinkLid } from './blink';
import { breathScale } from './breath';
import { EVAL_ORDER } from './evalOrder';
import { onTwos } from './onTwos';
import { clampJoint, pivotOrigin } from './pivot';
import { jointTransform, poseLerp, type PoseMap } from './poseLerp';
import { secondarySpring } from './secondarySpring';
import { takeAmount } from './take';
import type { CompiledBeat } from './useBeatActions';
import { beatActionState } from './useBeatActions';

export type RigPart = {
  id: string;
  kind: string;
  layer: number;
  parent?: string;
  asset?: string;
};

export type RigPlan = {
  character_id: string;
  parts: RigPart[];
  joints?: Record<string, { pivot?: [number, number]; rotation_deg?: [number, number] }>;
};

export type PoseLibrary = {
  poses: Array<{ id: string; joints: PoseMap }>;
};

type Props = {
  rig: RigPlan;
  poses: PoseLibrary;
  beats?: CompiledBeat[];
  /** Force a pose id (skips beat-driven pose). */
  poseId?: string;
  x?: number;
  y?: number;
  width?: number;
  height?: number;
  /** Map part id → staticFile path override */
  assets?: Record<string, string>;
  /** Character timing on twos (camera stays full-rate elsewhere). Default 2. */
  twosStep?: number;
  /** Soft follow lag for hair/ear/shell/tail kinds. Default 5. */
  secondaryLag?: number;
  /** Max head yaw degrees for take / double-take. Default 12. */
  takeDegrees?: number;
};

const SOFT_KINDS = new Set([
  'hair',
  'ear',
  'tail',
  'antenna',
  'scarf',
  'shell',
  'prop',
]);

function poseById(library: PoseLibrary, id: string | undefined): PoseMap {
  if (!id) return {};
  const hit = library.poses.find((p) => p.id === id);
  return hit?.joints ?? {};
}

function isSoftPart(part: RigPart): boolean {
  if (SOFT_KINDS.has(part.kind)) return true;
  const id = part.id.toLowerCase();
  return /hair|ear|tail|shell|scarf|antenna/.test(id);
}

/**
 * Layered cut-out / hybrid standee: base pose → breath → secondary → blink
 * (EVAL_ORDER). Character samples on twos; soft parts lag with secondarySpring.
 */
export const CutoutActor: React.FC<Props> = ({
  rig,
  poses,
  beats,
  poseId,
  x = 0,
  y = 0,
  width = 280,
  height = 360,
  assets = {},
  twosStep = 2,
  secondaryLag = 5,
  takeDegrees = 12,
}) => {
  const frame = useCurrentFrame();
  const charFrame = onTwos(frame, twosStep);
  let currentPose: PoseMap = poseById(poses, poseId ?? 'idle');
  let takeYaw = 0;

  if (!poseId && beats && beats.length) {
    const state = beatActionState(charFrame, beats);
    const posed = [...state.active].reverse().find((a) => a.pose);
    const targetId = posed?.pose ?? 'idle';
    const target = poseById(poses, targetId);
    const from = poseById(poses, 'idle');
    if (posed) {
      currentPose = poseLerp(state.local, from, target, {
        from: posed.at,
        to: posed.at + Math.min(posed.dur, 10),
      });
    } else {
      currentPose = target;
    }

    // look / notice → take whip on head (EVAL_ORDER look stage)
    const lookAct = [...state.active]
      .reverse()
      .find(
        (a) =>
          a.kind === 'look' ||
          (a.pose && /notice|peek|double.?take|take/i.test(a.pose)),
      );
    if (lookAct) {
      const dbl = !!(lookAct.pose && /double/i.test(lookAct.pose));
      takeYaw =
        takeAmount(state.local, { at: lookAct.at, double: dbl }) * takeDegrees;
    }
  }

  const breath = breathScale(charFrame, { amp: 0.01 });
  const parts = [...rig.parts].sort((a, b) => a.layer - b.layer);
  const lid = blinkLid(charFrame);

  return (
    <AbsoluteFill
      style={{
        left: x,
        top: y,
        width,
        height,
        right: 'auto',
        bottom: 'auto',
      }}
      data-eval-order={EVAL_ORDER.join('>')}
    >
      {parts.map((part) => {
        const joint = currentPose[part.id] ?? {};
        const constraint = rig.joints?.[part.id]?.rotation_deg;
        let rot =
          constraint && joint.rot !== undefined
            ? clampJoint(joint.rot, constraint)
            : joint.rot;

        // Head take yaw before secondary soft lag
        if (
          takeYaw !== 0 &&
          (part.kind === 'head' || part.id === 'head') &&
          typeof (rot ?? 0) === 'number'
        ) {
          rot = (rot ?? 0) + takeYaw;
          if (constraint) rot = clampJoint(rot, constraint);
        }

        // Secondary: soft parts lag behind lead rot (pure fn of charFrame)
        if (isSoftPart(part) && typeof rot === 'number') {
          rot = secondarySpring(charFrame, rot, {
            lag: secondaryLag,
            stiffness: 0.32,
            rest: 0,
          });
        }

        let scaleX = joint.scaleX ?? 1;
        let scaleY = joint.scaleY ?? 1;

        // Breath on torso / body (base → breath in EVAL_ORDER)
        if (part.kind === 'torso' || part.id === 'body') {
          scaleX *= breath.scaleX;
          scaleY *= breath.scaleY;
        }

        const isLid = part.kind === 'lid';
        if (isLid) {
          scaleY *= lid;
        }

        const pose = {
          ...joint,
          rot,
          scaleX,
          scaleY,
        };
        const origin = pivotOrigin(
          (rig.joints?.[part.id]?.pivot as [number, number] | undefined) ?? [
            0.5, 0.5,
          ],
        );
        const src = assets[part.id] ?? part.asset;

        return (
          <div
            key={part.id}
            style={{
              position: 'absolute',
              inset: 0,
              transform: jointTransform(pose),
              transformOrigin: origin,
              zIndex: part.layer,
            }}
            data-part-kind={part.kind}
          >
            {src ? (
              <Img
                src={
                  src.startsWith('http') || src.startsWith('data:')
                    ? src
                    : staticFile(src.replace(/^public\//, ''))
                }
                style={{ width: '100%', height: '100%', objectFit: 'contain' }}
              />
            ) : (
              <div
                style={{
                  position: 'absolute',
                  left: '20%',
                  right: '20%',
                  top: part.kind === 'lid' ? '18%' : '0%',
                  height: part.kind === 'lid' ? '12%' : '100%',
                  background:
                    part.kind === 'lid' ? 'rgba(20,18,16,0.85)' : 'transparent',
                  borderRadius: part.kind === 'lid' ? 4 : 0,
                }}
              />
            )}
          </div>
        );
      })}
    </AbsoluteFill>
  );
};
