/**
 * Same-world clay stand-in when Blender sit/stand WebMs are not yet mounted.
 * NOT for Ideogram flat stickers — solid clay colours + ContactShadow only.
 */
import React from 'react';
import { ContactShadow } from './ContactShadow';

export type ClayKind = 'qiqi' | 'tanbao';

const PALETTE: Record<
  ClayKind,
  { skin: string; hair: string; top: string; pants: string }
> = {
  qiqi: {
    skin: '#F0C9A0',
    hair: '#2B211B',
    top: '#E07A3D',
    pants: '#5C4E3F',
  },
  tanbao: {
    skin: '#7EC8E3',
    hair: '#3A6B8C',
    top: '#5BB8E0',
    pants: '#3D8FA8',
  },
};

type Props = {
  kind: ClayKind;
  left: number;
  /** Bottom of feet (stand) or bust shelf top when seated with occluder */
  top?: number;
  bottom?: number;
  width: number;
  /** seated = bust for desk pocket; stand = full figure on sand */
  pose?: 'seated' | 'stand';
  zIndex?: number;
};

export const ClayStandee: React.FC<Props> = ({
  kind,
  left,
  top,
  bottom,
  width,
  pose = 'stand',
  zIndex = 5,
}) => {
  const p = PALETTE[kind];
  const seated = pose === 'seated';
  const height = Math.round(width * (seated ? 1.05 : 1.45));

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
        pointerEvents: 'none',
      }}
    >
      {!seated ? (
        <ContactShadow
          left={width * 0.1}
          bottom={0}
          width={width * 0.8}
          lift={0}
          opacity={0.4}
          zIndex={0}
        />
      ) : null}
      {!seated ? (
        <>
          <div
            style={{
              position: 'absolute',
              left: '22%',
              bottom: 0,
              width: '24%',
              height: '34%',
              borderRadius: 12,
              backgroundColor: p.pants,
              border: '3px solid #2A2118',
            }}
          />
          <div
            style={{
              position: 'absolute',
              right: '22%',
              bottom: 0,
              width: '24%',
              height: '34%',
              borderRadius: 12,
              backgroundColor: p.pants,
              border: '3px solid #2A2118',
            }}
          />
        </>
      ) : null}
      <div
        style={{
          position: 'absolute',
          left: '14%',
          bottom: seated ? '8%' : '28%',
          width: '72%',
          height: seated ? '48%' : '34%',
          borderRadius: seated ? '36% 36% 18% 18%' : 20,
          backgroundColor: p.top,
          border: '3px solid #2A2118',
        }}
      />
      <div
        style={{
          position: 'absolute',
          left: '18%',
          top: seated ? '4%' : '2%',
          width: '64%',
          height: Math.round(width * (seated ? 0.58 : 0.5)),
          borderRadius: '50%',
          backgroundColor: p.skin,
          border: '3px solid #2A2118',
        }}
      >
        <div
          style={{
            position: 'absolute',
            left: '6%',
            top: '-12%',
            width: '88%',
            height: '40%',
            borderRadius: '16px 16px 4px 4px',
            backgroundColor: p.hair,
          }}
        />
        <div
          style={{
            position: 'absolute',
            left: '24%',
            top: '44%',
            width: 11,
            height: 11,
            borderRadius: '50%',
            backgroundColor: '#2A2118',
          }}
        />
        <div
          style={{
            position: 'absolute',
            right: '24%',
            top: '44%',
            width: 11,
            height: 11,
            borderRadius: '50%',
            backgroundColor: '#2A2118',
          }}
        />
        <div
          style={{
            position: 'absolute',
            left: '32%',
            top: '64%',
            width: '36%',
            height: 8,
            borderRadius: 6,
            borderBottom: '3px solid #2A2118',
          }}
        />
      </div>
    </div>
  );
};
