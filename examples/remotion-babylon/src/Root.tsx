import React from "react";
import { Composition } from "remotion";
import { BabylonShot } from "./BabylonShot";

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="BabylonShot"
      component={BabylonShot}
      durationInFrames={90}
      fps={30}
      width={1920}
      height={1080}
    />
  );
};
