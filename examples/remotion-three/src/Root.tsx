import React from "react";
import { Composition } from "remotion";
import { Web3D } from "./Web3D";

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="Web3D"
      component={Web3D}
      durationInFrames={90}
      fps={30}
      width={1920}
      height={1080}
    />
  );
};
