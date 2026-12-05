import React from "react";
import { Composition } from "remotion";
import { P5Shot } from "./P5Shot";

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="P5Shot"
      component={P5Shot}
      durationInFrames={90}
      fps={30}
      width={1920}
      height={1080}
    />
  );
};
