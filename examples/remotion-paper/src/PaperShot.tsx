import paper from "paper";
import React, { useEffect, useRef } from "react";
import {
  AbsoluteFill,
  continueRender,
  delayRender,
  interpolate,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

type Bag = {
  scope: paper.PaperScope;
  path: paper.Path;
  label: paper.PointText;
};

/**
 * look: remotion_2d
 * Paper.js path. No view.play(); Remotion owns the frame.
 */
export const PaperShot: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const bagRef = useRef<Bag | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) {
      return;
    }
    const handle = delayRender("paper-init");
    const scope = new paper.PaperScope();
    scope.setup(canvas);
    const path = new scope.Path({
      strokeColor: new scope.Color("#FFD777"),
      strokeWidth: 5,
      strokeCap: "round",
    });
    const label = new scope.PointText({
      point: [width / 2, height - 90],
      justification: "center",
      fillColor: new scope.Color("#F3ECDF"),
      fontFamily: "Georgia, serif",
      fontSize: 42,
      content: "Paper.js · 贝塞尔描边",
    });
    bagRef.current = { scope, path, label };
    scope.view.update();
    continueRender(handle);
    return () => {
      bagRef.current = null;
      scope.project.clear();
    };
  }, [width, height]);

  useEffect(() => {
    const bag = bagRef.current;
    if (!bag) {
      return;
    }
    const handle = delayRender(`paper-${frame}`);
    const t = frame / fps;
    const progress = interpolate(frame, [0, 70], [0.28, 1], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    });
    const { scope, path } = bag;
    path.removeSegments();
    const cx = width / 2;
    const cy = height / 2 - 20;
    const n = Math.max(12, Math.floor(12 + progress * 24));
    for (let i = 0; i < n; i++) {
      const u = i / Math.max(1, n - 1);
      const a = u * Math.PI * 2.4 * progress + t * 0.35;
      const r = 110 + u * 260;
      path.add(
        new scope.Point(
          cx + Math.cos(a) * r * (0.62 + 0.18 * Math.sin(t + u * 4)),
          cy + Math.sin(a * 1.15) * r * 0.48,
        ),
      );
    }
    path.smooth({ type: "continuous" });
    bag.label.opacity = 0.75 + 0.25 * Math.sin(t * 2);
    scope.view.update();
    requestAnimationFrame(() => continueRender(handle));
  }, [frame, fps, width, height]);

  return (
    <AbsoluteFill style={{ backgroundColor: "#0c1018" }}>
      <canvas ref={canvasRef} width={width} height={height} />
    </AbsoluteFill>
  );
};
