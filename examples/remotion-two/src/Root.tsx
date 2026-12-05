import React from "react";
import { Composition } from "remotion";
import { TwoShot } from "./TwoShot";

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="TwoShot"
      component={TwoShot}
      durationInFrames={90}
      fps={30}
      width={1920}
      height={1080}
    />
  );
};
