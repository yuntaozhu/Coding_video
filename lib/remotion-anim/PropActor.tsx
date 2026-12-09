import React from 'react';
import { AbsoluteFill, Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from 'remotion';
import { anticipationRelease, impactSquash } from './anticipation';
import { oddRuleDrop } from './oddRule';
import { overshootSettle } from './followThrough';
import { ContactShadow } from './ContactShadow';
import { jumpShadowLift } from './jumpShadow';
import { propStateAt } from './propState';
import type { CompiledBeat } from './useBeatActions';
import { beatActionState } from './useBeatActions';

type Props = {
  beats: CompiledBeat[];
  /** staticFile-relative path under public/ */
  src?: string;
  x?: number;
  y?: number;
  width?: number;
  height?: number;
  /** Extra rotation in degrees, added on top of pose motion. */
  tilt?: number;
  /** Match actions whose target is prop or token */
  target?: 'prop' | 'token';
};

const STATE_TINT: Record<string, string> = {
  idle: 'linear-gradient(180deg, #f0c27a, #c9843e)',
  armed: 'linear-gradient(180deg, #e8a87c, #c9843e)',
  airborne: 'linear-gradient(180deg, #f5d08a, #e0a050)',
  impact: 'linear-gradient(180deg, #fff0c8, #e8b86a)',
  settled: 'linear-gradient(180deg, #c9843e, #8f5a2a)',
  locked: 'linear-gradient(180deg, #8f5a2a, #5a3a1a)',
};

/**
 * Prop / hinge / token driven by compiled actions + prop FSM.
 */
export const PropActor: React.FC<Props> = ({
  beats,
  src,
  x = 960,
  y = 420,
  width = 160,
  height = 200,
  tilt = 0,
  target = 'prop',
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const { beat, local, active } = beatActionState(frame, beats);

  const events = (beat?.actions ?? []).filter(
    (a) =>
      a.target === target ||
      a.target === 'token' ||
      a.kind === 'impact' ||
      ['fall', 'wag_ok', 'lock', 'stick', 'fail_wind'].includes(a.pose ?? ''),
  );
  const { state, pose } = propStateAt(local, events);

  const propActions = active.filter(
    (a) => a.target === target || a.target === 'token' || a.kind === 'impact',
  );
  const impact = active.find((a) => a.kind === 'impact');

  let rot = 0;
  let tx = 0;
  let ty = 0;
  let scaleX = 1;
  let scaleY = 1;
  let heightNorm = 0;

  if (beat) {
    const fall = (beat.actions ?? []).find(
      (a) => a.pose === 'fall' && (a.target === target || !a.target),
    );
    if (fall && local >= fall.at) {
      const t = Math.min(1, (local - fall.at) / Math.max(fall.dur, 1));
      ty = oddRuleDrop(local, {
        from: fall.at,
        steps: 5,
        stepFrames: Math.max(2, Math.floor(fall.dur / 5)),
        unit: 14,
      });
      rot = interpolate(t, [0, 1], [0, 55], { extrapolateRight: 'clamp' });
      heightNorm = interpolate(t, [0, 0.55, 1], [0.15, 1, 0.05], {
        extrapolateRight: 'clamp',
      });
    }

    const wag = (beat.actions ?? []).find((a) => a.pose === 'wag_ok');
    if (wag && local >= wag.at && local < wag.at + wag.dur) {
      const p = spring({
        frame: local - wag.at,
        fps,
        config: { damping: 12, stiffness: 120 },
      });
      rot = Math.sin(p * Math.PI * 2) * 12;
    }

    const lock = (beat.actions ?? []).find((a) => a.pose === 'lock');
    if (lock && local >= lock.at) {
      const wind = anticipationRelease(local, {
        windFrom: lock.at - 8,
        windTo: lock.at,
        actionTo: lock.at + lock.dur,
      });
      rot = wind * -18;
      if (wind > 0) {
        const settle = overshootSettle(local, {
          hitAt: lock.at + Math.floor(lock.dur * 0.5),
          settleBy: lock.at + lock.dur,
          peak: 1.08,
        });
        scaleX = settle;
        scaleY = 2 - settle;
      }
    }

    const stick = (beat.actions ?? []).find((a) => a.pose === 'stick');
    if (stick && local >= stick.at) {
      const p = interpolate(local, [stick.at, stick.at + stick.dur], [0, 1], {
        extrapolateLeft: 'clamp',
        extrapolateRight: 'clamp',
      });
      scaleX = 1 + p * 0.06;
      scaleY = 1 - p * 0.04;
      ty = -p * 20;
      heightNorm = Math.max(heightNorm, p * 0.35);
    }

    if (state === 'armed' && heightNorm < 0.05) {
      const arm = events.find((e) => e.pose === 'fail_wind' || e.pose === 'windup');
      if (arm && local >= arm.at) {
        rot += Math.sin((local - arm.at) / 3) * 4;
      }
    }
  }

  if (impact && beat) {
    const squash = impactSquash(local, impact.at, 10);
    scaleX *= squash.scaleX;
    scaleY *= squash.scaleY;
  }

  const lift = jumpShadowLift(heightNorm);
  void pose;
  void propActions;

  const imgSrc = src
    ? src.startsWith('http')
      ? src
      : staticFile(src.replace(/^public\//, ''))
    : null;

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
      data-prop-state={state}
    >
      <ContactShadow
        left={width * 0.15}
        bottom={4}
        width={width * 0.7}
        lift={lift}
        zIndex={1}
      />
      <div
        style={{
          position: 'absolute',
          inset: 0,
          transform: `translate(${tx}px, ${ty}px) rotate(${rot + tilt}deg) scale(${scaleX}, ${scaleY})`,
          transformOrigin: '50% 85%',
          zIndex: 2,
        }}
      >
        {imgSrc ? (
          <Img src={imgSrc} style={{ width: '100%', height: '100%', objectFit: 'contain' }} />
        ) : (
          <div
            style={{
              width: '70%',
              height: '80%',
              margin: '10% auto',
              borderRadius: 12,
              background: STATE_TINT[state] ?? STATE_TINT.idle,
              border: '3px solid #5a3a1a',
            }}
          />
        )}
      </div>
    </AbsoluteFill>
  );
};
