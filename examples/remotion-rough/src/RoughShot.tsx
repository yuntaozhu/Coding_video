import React, { useEffect, useRef } from "react";
import {
  AbsoluteFill,
  continueRender,
  delayRender,
  interpolate,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import rough from "roughjs/bin/rough";

/**
 * look: remotion_2d
 * rough.js chalk strokes. Seeded from frame — no Math.random during render.
 */
export const RoughShot: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) {
      return;
    }
    const handle = delayRender(`rough-${frame}`);
    const ctx = canvas.getContext("2d");
    if (!ctx) {
      continueRender(handle);
      return;
    }
    ctx.fillStyle = "#1a2218";
    ctx.fillRect(0, 0, width, height);

    const seed = 1000 + frame;
    const rc = rough.canvas(canvas, { seed });
    const progress = interpolate(frame, [0, 75], [0.35, 1], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    });
    const t = frame / fps;

    const cx = width / 2;
    const cy = height / 2 - 40;
    const boxW = 540 + progress * 40;
    const boxH = 300;
    rc.rectangle(cx - boxW / 2, cy - boxH / 2, boxW, boxH, {
      stroke: "#E8E0C8",
      strokeWidth: 3,
      roughness: 1.6,
      bowing: 1.2,
      fill: "rgba(232,224,200,0.06)",
      fillStyle: "hachure",
      hachureGap: 10,
      seed,
    });

    const x0 = cx - 200;
    const y0 = cy + 50;
    const x1 = cx - 200 + 400 * progress;
    const y1 = cy + 50 - 140 * progress;
    rc.line(x0, y0, x1, y1, {
      stroke: "#FFD777",
      strokeWidth: 4,
      roughness: 2.1,
      seed: seed + 7,
    });

    const r = 36 + 10 * Math.sin(t * 2);
    rc.circle(cx + 140 * progress, cy - 50, r * 2, {
      stroke: "#5AB8FF",
      strokeWidth: 3,
      roughness: 1.8,
      seed: seed + 13,
    });

    ctx.fillStyle = "#F3ECDF";
    ctx.font = "42px Georgia, serif";
    ctx.textAlign = "center";
    ctx.fillText("rough.js · 粉笔手绘", width / 2, height - 90);

    requestAnimationFrame(() => continueRender(handle));
  }, [frame, fps, width, height]);

  return (
    <AbsoluteFill style={{ backgroundColor: "#1a2218" }}>
      <canvas ref={canvasRef} width={width} height={height} />
    </AbsoluteFill>
  );
};
