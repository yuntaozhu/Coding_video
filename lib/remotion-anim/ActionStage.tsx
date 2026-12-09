import React, { type ReactNode } from 'react';
import { AbsoluteFill, useCurrentFrame } from 'remotion';
import { CameraKick } from './CameraKick';
import { HitShake } from './HitShake';
import { ImpactFlash } from './ImpactFlash';
import { hitFlashAmount } from './hitFlash';
import type { CompiledBeat } from './useBeatActions';
import { beatActionState } from './useBeatActions';
import { blinkLid } from './blink';
import { breathScale } from './breath';
import { movingHold } from './roleMotion';

type Props = {
  children: ReactNode;
  beats: CompiledBeat[];
  /** Extra global impact frames (composition time). */
  extraHits?: number[];
  showFlash?: boolean;
  showShake?: boolean;
  /** Apply subtle idle transform to a wrapper around children when living_idle. */
  livingIdle?: boolean;
};

function collectHits(beats: CompiledBeat[]): number[] {
  const hits: number[] = [];
  for (const b of beats) {
    for (const a of b.actions ?? []) {
      if (a.kind === 'impact') {
        hits.push(b.from + a.at);
      }
      if (a.fx?.includes('kick') || a.fx?.includes('punch')) {
        hits.push(b.from + a.at);
      }
    }
    if (b.cam === 'kick' || b.cam === 'punch') {
      // soft mid-beat accent if no explicit impact
      const hasImpact = (b.actions ?? []).some((a) => a.kind === 'impact');
      if (!hasImpact) {
        hits.push(b.from + Math.floor(b.dur * 0.35));
      }
    }
  }
  return [...new Set(hits)].sort((a, b) => a - b);
}

function nearestHit(frame: number, hits: number[], window = 18): number | undefined {
  let best: number | undefined;
  let bestDist = window + 1;
  for (const h of hits) {
    const d = frame - h;
    if (d >= 0 && d < bestDist) {
      best = h;
      bestDist = d;
    }
  }
  return best;
}

/**
 * Drive camera kick / flash / shake / living idle from compiled BEATS.
 * Drop-in wrapper for a Remotion cartoon composition (no VO required).
 */
export const ActionStage: React.FC<Props> = ({
  children,
  beats,
  extraHits = [],
  showFlash = true,
  showShake = true,
  livingIdle = true,
}) => {
  const frame = useCurrentFrame();
  const hits = [...collectHits(beats), ...extraHits];
  const hitAt = nearestHit(frame, hits);
  const state = beatActionState(frame, beats);

  const flash = hitAt === undefined ? 0 : hitFlashAmount(frame, hitAt, 5);

  let idleStyle: React.CSSProperties = {};
  if (livingIdle && state.livingIdle) {
    const breath = breathScale(frame, { phase: state.beat?.from ?? 0 });
    const hold = movingHold(frame, { phase: state.beat?.from ?? 0 });
    idleStyle = {
      transform: `translate(${hold.x}px, ${hold.y}px) scale(${breath.scaleX * hold.scale}, ${breath.scaleY})`,
      transformOrigin: '50% 80%',
    };
  }

  // Expose blink envelope via CSS var for child lids if they opt in
  const lid = blinkLid(frame, { phase: (state.beat?.from ?? 0) % 90 });

  const stage = (
    <AbsoluteFill style={{ ...idleStyle, ['--cartoon-lid' as string]: String(lid) }}>
      {children}
      {showFlash ? <ImpactFlash amount={flash} /> : null}
    </AbsoluteFill>
  );

  const shaken =
    showShake && hitAt !== undefined ? (
      <HitShake hitAt={hitAt} duration={14} amp={5}>
        {stage}
      </HitShake>
    ) : (
      stage
    );

  return (
    <CameraKick
      hitAt={hitAt}
      creepFrom={state.beat?.from ?? 0}
      creepRate={state.beat?.cam === 'creep' || state.beat?.cam === 'crane' ? 0.0025 : 0.0012}
    >
      {shaken}
    </CameraKick>
  );
};
