import React from 'react';
import { Composition } from 'remotion';
import { CartoonFilm, CartoonFilmMeta } from './CartoonFilm';

export const RemotionRoot: React.FC = () => (
  <Composition
    id={CartoonFilmMeta.id}
    component={CartoonFilm}
    durationInFrames={CartoonFilmMeta.durationInFrames}
    fps={CartoonFilmMeta.fps}
    width={CartoonFilmMeta.width}
    height={CartoonFilmMeta.height}
  />
);
