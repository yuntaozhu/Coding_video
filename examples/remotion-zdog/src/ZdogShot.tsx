import React, { useEffect, useRef } from "react";
import {
  AbsoluteFill,
  continueRender,
  delayRender,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
// @ts-expect-error zdog has no official types in this example
import Zdog from "zdog";

/**
 * look: remotion_2d
 * Zdog illustration. Pose from frame only — never zdog animate loop.
 */
export const ZdogShot: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const illoRef = useRef<Zdog.Illustration | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) {
      return;
    }
    const handle = delayRender("zdog-init");
    const illo = new Zdog.Illustration({
      element: canvas,
      zoom: 1.15,
      dragRotate: false,
    });
    new Zdog.Box({
      addTo: illo,
      width: 120,
      height: 120,
      depth: 120,
      stroke: false,
      color: "#c4552a",
      leftFace: "#8a3a1c",
      rightFace: "#e07a45",
      topFace: "#ffd777",
      bottomFace: "#5a220c",
    });
    new Zdog.Ellipse({
      addTo: illo,
      diameter: 48,
      stroke: 10,
      color: "#5ab8ff",
      translate: { y: -110 },
    });
    illoRef.current = illo;
    illo.updateRenderGraph();
    continueRender(handle);
    return () => {
      illoRef.current = null;
    };
  }, []);

  useEffect(() => {
    const illo = illoRef.current;
    if (!illo) {
      return;
    }
    const handle = delayRender(`zdog-${frame}`);
    const t = frame / fps;
    illo.rotate.y = t * 0.9;
    illo.rotate.x = Math.sin(t * 1.2) * 0.25;
    illo.updateRenderGraph();
    requestAnimationFrame(() => continueRender(handle));
  }, [frame, fps]);

  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#14120f",
        justifyContent: "center",
        alignItems: "center",
      }}
    >
      <canvas ref={canvasRef} width={width} height={height} />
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
        Zdog · 伪三维
      </div>
    </AbsoluteFill>
  );
};
