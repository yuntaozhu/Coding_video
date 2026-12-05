import React from "react";
import { Composition } from "remotion";
import { PixiShot } from "./PixiShot";

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="PixiShot"
      component={PixiShot}
      durationInFrames={90}
      fps={30}
      width={1920}
      height={1080}
    />
  );
};
