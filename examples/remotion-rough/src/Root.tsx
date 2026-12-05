import React from "react";
import { Composition } from "remotion";
import { RoughShot } from "./RoughShot";

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="RoughShot"
      component={RoughShot}
      durationInFrames={90}
      fps={30}
      width={1920}
      height={1080}
    />
  );
};
