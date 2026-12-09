import React from 'react';
import { useCurrentFrame } from 'remotion';
import {
  cameraKick,
  cameraPunch,
  cameraTransform,
  holdCreep,
} from './camera';

/** Wraps children with punch / kick / creep camera motion. */
export const CameraKick: React.FC<{
  children: React.ReactNode;
  hitAt?: number;
  punchWidth?: number;
  kickDuration?: number;
  kickAmplitude?: number;
  creepFrom?: number;
  creepRate?: number;
  origin?: string;
}> = ({
  children,
  hitAt,
  punchWidth = 12,
  kickDuration = 7,
  kickAmplitude = 10,
  creepFrom = 0,
  creepRate = 0.002,
  origin,
}) => {
  const frame = useCurrentFrame();
  const punch =
    hitAt === undefined ? 0 : cameraPunch(frame, hitAt, punchWidth);
  const kick =
    hitAt === undefined
      ? { x: 0, y: 0 }
      : cameraKick(frame, hitAt, {
          duration: kickDuration,
          amplitude: kickAmplitude,
        });
  const creep = holdCreep(frame, creepFrom, creepRate);

  return (
    <div
      style={{
        position: 'absolute',
        inset: 0,
        ...cameraTransform({ punch, kick, creep, origin }),
      }}
    >
      {children}
    </div>
  );
};
