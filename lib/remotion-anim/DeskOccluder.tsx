import React from 'react';
import { Img, staticFile } from 'remotion';

/**
 * Soft desk occlusion: re-draw the plate from tableTop down so seated
 * characters read behind the painted tabletop (grounding-hybrid contract).
 */
export const DeskOccluder: React.FC<{
  /** public/-relative plate path */
  src: string;
  tableTop: number;
  zIndex?: number;
}> = ({ src, tableTop, zIndex = 8 }) => (
  <div
    style={{
      position: 'absolute',
      inset: 0,
      zIndex,
      pointerEvents: 'none',
      WebkitMaskImage: `linear-gradient(to bottom, transparent ${tableTop - 6}px, #000 ${tableTop + 10}px)`,
      maskImage: `linear-gradient(to bottom, transparent ${tableTop - 6}px, #000 ${tableTop + 10}px)`,
    }}
  >
    <Img
      src={staticFile(src.replace(/^public\//, ''))}
      style={{
        position: 'absolute',
        inset: 0,
        width: '100%',
        height: '100%',
        objectFit: 'cover',
      }}
    />
  </div>
);
