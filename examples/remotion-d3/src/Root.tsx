import React from "react";
import { Composition } from "remotion";
import { D3Shot } from "./D3Shot";

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="D3Shot"
      component={D3Shot}
      durationInFrames={90}
      fps={30}
      width={1920}
      height={1080}
    />
  );
};
