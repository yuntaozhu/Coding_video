import React from "react";
import { Circle, Layer, Line, Stage, Text } from "react-konva";
import {
  AbsoluteFill,
  interpolate,
  random,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

/**
 * look: remotion_2d
 * Konva HUD / map overlay. No Konva animation ticker — Remotion owns time.
 */
export const KonvaShot: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const t = frame / fps;
  const sweep = interpolate(frame, [0, 60], [0, Math.PI * 2], {
    extrapolateRight: "clamp",
  });

  const nodes = Array.from({ length: 8 }, (_, i) => {
    const seed = random(`konva-node-${i}`);
    const a = seed * Math.PI * 2 + t * 0.35;
    const r = 160 + seed * 220;
    return {
      x: width / 2 + Math.cos(a) * r * 0.55,
      y: height / 2 + Math.sin(a) * r * 0.35,
      warm: seed > 0.65,
    };
  });

  return (
    <AbsoluteFill style={{ backgroundColor: "#0a1018" }}>
      <Stage width={width} height={height}>
        <Layer>
          <Circle
            x={width / 2}
            y={height / 2}
            radius={260}
            stroke="#1e3a5f"
            strokeWidth={2}
          />
          <Circle
            x={width / 2}
            y={height / 2}
            radius={140}
            stroke="#2a5080"
            strokeWidth={1.5}
            dash={[8, 10]}
          />
          <Line
            points={[
              width / 2,
              height / 2,
              width / 2 + Math.cos(sweep) * 260,
              height / 2 + Math.sin(sweep) * 260,
            ]}
            stroke="#5ab8ff"
            strokeWidth={2}
            opacity={0.85}
          />
          {nodes.map((n, i) => (
            <Circle
              key={i}
              x={n.x}
              y={n.y}
              radius={n.warm ? 10 : 6}
              fill={n.warm ? "#ffd777" : "#5ab8ff"}
              opacity={0.75 + (i % 3) * 0.08}
            />
          ))}
          <Text
            text="Konva · HUD"
            x={0}
            y={height - 110}
            width={width}
            align="center"
            fontSize={42}
            fontFamily="Georgia, serif"
            fill="#f3ecdf"
          />
        </Layer>
      </Stage>
    </AbsoluteFill>
  );
};
