import React from "react";
import { Composition } from "remotion";
import { AnimeShot } from "./AnimeShot";

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="AnimeShot"
      component={AnimeShot}
      durationInFrames={90}
      fps={30}
      width={1920}
      height={1080}
    />
  );
};
