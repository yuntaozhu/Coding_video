import React from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import sim from "../public/sim.json";

type Body = { x: number; y: number; z: number };
type SimDoc = {
  fps: number;
  frames: { bodies: Body[] }[];
};

const doc = sim as SimDoc;

/**
 * look: sim_bake
 * Reads poses from public/sim.json (npm run bake). No Rapier in the render path.
 */
export const SimShot: React.FC = () => {
  const frame = useCurrentFrame();
  const row = doc.frames[Math.min(frame, doc.frames.length - 1)];
  const bodies = row?.bodies ?? [];

  return (
    <AbsoluteFill style={{ backgroundColor: "#10141c" }}>
      <div
        style={{
          position: "absolute",
          left: 240,
          right: 240,
          bottom: 220,
          height: 16,
          borderRadius: 8,
          backgroundColor: "#2a3344",
        }}
      />
      {bodies.map((b, i) => {
        const left = 960 + b.x * 140;
        const top = 720 - b.y * 140;
        return (
          <div
            key={i}
            style={{
              position: "absolute",
              left,
              top,
              width: 56,
              height: 56,
              marginLeft: -28,
              marginTop: -28,
              borderRadius: "50%",
              background:
                "radial-gradient(circle at 30% 28%, #ffe29a, #c4552a 55%, #5a220c)",
              boxShadow: "0 8px 24px rgba(0,0,0,0.4)",
            }}
          />
        );
      })}
      <div
        style={{
          position: "absolute",
          left: 0,
          right: 0,
          bottom: 72,
          textAlign: "center",
          color: "#f3ecdf",
          fontSize: 40,
          fontFamily: "Georgia, serif",
        }}
      >
        Rapier bake · 帧上取样
      </div>
    </AbsoluteFill>
  );
};
