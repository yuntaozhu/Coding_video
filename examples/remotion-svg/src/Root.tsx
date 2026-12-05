import React from "react";
import { Composition } from "remotion";
import { SvgShot } from "./SvgShot";

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="SvgShot"
      component={SvgShot}
      durationInFrames={90}
      fps={30}
      width={1920}
      height={1080}
    />
  );
};
