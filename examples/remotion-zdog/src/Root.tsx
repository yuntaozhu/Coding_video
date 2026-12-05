import React from "react";
import { Composition } from "remotion";
import { ZdogShot } from "./ZdogShot";

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="ZdogShot"
      component={ZdogShot}
      durationInFrames={90}
      fps={30}
      width={1920}
      height={1080}
    />
  );
};
