/**
 * Place hero + buddy from placement.json onto named grounds.
 * Prefer Blender alpha clips; fall back to ClayStandee (same clay palette).
 * Never mounts Ideogram flat stickers.
 */
import React from 'react';
import { useCurrentFrame, useVideoConfig } from 'remotion';
import type { BlenderClipInfo } from '../components/BlenderClip';
import { BlenderClip } from '../components/BlenderClip';
import { beatAtFrame } from './beatClock';
import { ClayStandee, type ClayKind } from './ClayStandee';
import { ContactShadow } from './ContactShadow';
import {
  isDeskGround,
  isSandGround,
  placementForBeat,
  seatsFromPlacement,
  xyToBox,
  type PlacementDoc,
} from './placementAt';
import type { CompiledBeat } from './useBeatActions';

export type CastClipMap = {
  qiqiSit?: BlenderClipInfo;
  qiqiStand?: BlenderClipInfo;
  tanbaoSit?: BlenderClipInfo;
  tanbaoStand?: BlenderClipInfo;
};

type Props = {
  beats: CompiledBeat[];
  placement?: PlacementDoc | null;
  clips?: CastClipMap;
  /** Composition width override (defaults to video config) */
  frameW?: number;
  frameH?: number;
};

function StandeeOrClip(props: {
  kind: ClayKind;
  clip?: BlenderClipInfo;
  left: number;
  top?: number;
  bottom?: number;
  width: number;
  pose: 'seated' | 'stand';
  zIndex: number;
}) {
  const { kind, clip, left, top, bottom, width, pose, zIndex } = props;
  const height = Math.round(width * (pose === 'seated' ? 1.05 : 1.45));

  if (clip) {
    return (
      <div
        style={{
          position: 'absolute',
          left,
          top,
          bottom,
          width,
          height,
          zIndex,
          overflow: pose === 'seated' ? 'hidden' : undefined,
          borderRadius: pose === 'seated' ? '40px 40px 8px 8px' : undefined,
        }}
      >
        {pose === 'stand' ? (
          <ContactShadow
            left={width * 0.1}
            bottom={0}
            width={width * 0.8}
            lift={0}
            opacity={0.38}
            zIndex={0}
          />
        ) : null}
        <BlenderClip
          clip={clip}
          volume={0}
          style={{
            left: 0,
            top: 0,
            width: '100%',
            height: '100%',
          }}
          clipStyle={{
            objectFit: pose === 'stand' ? 'contain' : 'cover',
            objectPosition: pose === 'stand' ? 'center bottom' : 'center top',
            filter: 'drop-shadow(0 10px 16px rgba(42,33,24,0.28))',
          }}
        />
      </div>
    );
  }

  return (
    <ClayStandee
      kind={kind}
      left={left}
      top={top}
      bottom={bottom}
      width={width}
      pose={pose}
      zIndex={zIndex}
    />
  );
}

export const GroundedCast: React.FC<Props> = ({
  beats,
  placement,
  clips = {},
  frameW,
  frameH,
}) => {
  const frame = useCurrentFrame();
  const { width: vw, height: vh } = useVideoConfig();
  const W = frameW ?? vw;
  const H = frameH ?? vh;
  const beat = beatAtFrame(frame, beats);
  const row = placementForBeat(placement, beat);
  const seats = seatsFromPlacement(placement);
  const ground = beat?.ground ?? 'desk_shelf';
  const desk = isDeskGround(ground);
  const sand = isSandGround(ground);
  const scale = row?.scale ?? 1;

  const heroW = Math.round((desk ? 320 : 420) * scale);
  const buddyW = Math.round((desk ? 280 : 380) * scale);
  const heroH = Math.round(heroW * (desk ? 1.05 : 1.55));
  const buddyH = Math.round(buddyW * (desk ? 1.05 : 1.55));

  const heroXy = row?.hero_xy ?? ([0.35, desk ? 0.48 : 0.88] as [number, number]);
  const buddyXy = row?.buddy_xy ?? ([0.55, desk ? 0.48 : 0.88] as [number, number]);

  let heroBox = xyToBox(heroXy, W, H, heroW, heroH);
  let buddyBox = xyToBox(buddyXy, W, H, buddyW, buddyH);

  // Desk: pin bust bottoms toward tableTop so DeskOccluder covers lower body.
  if (desk) {
    const bustBottom = seats.tableTop + 20;
    heroBox = { left: heroBox.left, top: bustBottom - heroH };
    buddyBox = { left: buddyBox.left, top: bustBottom - buddyH };
  }

  // Sand: plant feet at sandY
  if (sand) {
    heroBox = { left: heroBox.left, top: seats.sandY - heroH };
    buddyBox = { left: buddyBox.left, top: seats.sandY - buddyH };
  }

  const pose = desk ? 'seated' : 'stand';

  return (
    <>
      <StandeeOrClip
        kind="qiqi"
        clip={desk ? clips.qiqiSit : clips.qiqiStand}
        left={heroBox.left}
        top={heroBox.top}
        width={heroW}
        pose={pose}
        zIndex={4}
      />
      <StandeeOrClip
        kind="tanbao"
        clip={desk ? clips.tanbaoSit : clips.tanbaoStand}
        left={buddyBox.left}
        top={buddyBox.top}
        width={buddyW}
        pose={pose}
        zIndex={5}
      />
    </>
  );
};
