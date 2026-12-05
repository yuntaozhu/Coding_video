import React from "react";
import { Composition } from "remotion";
import { KonvaShot } from "./KonvaShot";

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="KonvaShot"
      component={KonvaShot}
      durationInFrames={90}
      fps={30}
      width={1920}
      height={1080}
    />
  );
};
