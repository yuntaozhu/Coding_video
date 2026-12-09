import React from 'react';
import { CartoonFilmDelivery } from '../../../lib/remotion-anim';
import type { PlacementDoc } from '../../../lib/remotion-anim';
import { BEATS, CARTOON_DURATION_FRAMES } from './generated/cartoonCues';
import placementJson from '../artifacts/cartoon/placement.json';

const placement = placementJson as PlacementDoc;

export const CartoonFilm: React.FC = () => (
  <CartoonFilmDelivery
    beats={BEATS as any}
    placement={{
      ...placement,
      grounds: {
        tableTop: 505,
        sandY: 920,
        rugY: 980,
        ...(placement as PlacementDoc).grounds,
      },
    }}
    // Smoke uses solid plate children (no Ideogram assets in this example)
    livingPlateSrc={undefined}
    bayPlateSrc={undefined}
    background="#F2E6D4"
  />
);

export const CartoonFilmMeta = {
  id: 'CartoonFilm',
  fps: 30,
  width: 1920,
  height: 1080,
  durationInFrames: CARTOON_DURATION_FRAMES,
} as const;
