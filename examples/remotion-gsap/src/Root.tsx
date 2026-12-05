import React from "react";
import { Composition } from "remotion";
import { GsapShot } from "./GsapShot";

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="GsapShot"
      component={GsapShot}
      durationInFrames={90}
      fps={30}
      width={1920}
      height={1080}
    />
  );
};
