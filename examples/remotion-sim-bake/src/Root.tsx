import React from "react";
import { Composition } from "remotion";
import { SimShot } from "./SimShot";

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="SimShot"
      component={SimShot}
      durationInFrames={90}
      fps={30}
      width={1920}
      height={1080}
    />
  );
};
