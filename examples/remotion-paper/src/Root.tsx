import React from "react";
import { Composition } from "remotion";
import { PaperShot } from "./PaperShot";

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="PaperShot"
      component={PaperShot}
      durationInFrames={90}
      fps={30}
      width={1920}
      height={1080}
    />
  );
};
