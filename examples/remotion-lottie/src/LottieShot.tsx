import { Lottie, LottieAnimationData } from "@remotion/lottie";
import React from "react";
import { AbsoluteFill } from "remotion";
import mark from "./mark.json";

/**
 * look: remotion_2d
 * After Effects / IconScout Lottie driven by the composition timeline.
 */
export const LottieShot: React.FC = () => {
  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#0c1018",
        justifyContent: "center",
        alignItems: "center",
      }}
    >
      <Lottie
        animationData={mark as LottieAnimationData}
        style={{ width: 520, height: 520 }}
      />
      <div
        style={{
          position: "absolute",
          bottom: 72,
          width: "100%",
          textAlign: "center",
          color: "#f3ecdf",
          fontFamily: "Georgia, serif",
          fontSize: 42,
        }}
      >
        Lottie · 帧对齐
      </div>
    </AbsoluteFill>
  );
};
