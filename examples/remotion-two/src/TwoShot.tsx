import React, { useEffect, useRef } from "react";
import {
  AbsoluteFill,
  continueRender,
  delayRender,
  interpolate,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import Two from "two.js";

type Bag = {
  two: Two;
  arcs: Two.ArcSegment[];
  label: Two.Text;
};

/**
 * look: remotion_2d
 * Two.js vector scene. Pose from frame only.
 */
export const TwoShot: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const hostRef = useRef<HTMLDivElement>(null);
  const bagRef = useRef<Bag | null>(null);

  useEffect(() => {
    const host = hostRef.current;
    if (!host) {
      return;
    }
    const handle = delayRender("two-init");
    const two = new Two({
      type: Two.Types.canvas,
      width,
      height,
      autostart: false,
    }).appendTo(host);

    const arcs: Two.ArcSegment[] = [];
    for (let i = 0; i < 5; i++) {
      const arc = two.makeArcSegment(
        width / 2,
        height / 2 - 20,
        80 + i * 55,
        95 + i * 55,
        0,
        Math.PI * 1.4,
      );
      arc.noFill();
      arc.stroke = i % 2 === 0 ? "#FFD777" : "#C4A86A";
      arc.linewidth = 3;
      arcs.push(arc);
    }
    const label = two.makeText("Two.js · 矢量板书", width / 2, height - 90);
    label.fill = "#F3ECDF";
    label.size = 42;
    label.family = "Georgia, serif";

    bagRef.current = { two, arcs, label };
    two.update();
    continueRender(handle);

    return () => {
      bagRef.current = null;
      two.clear();
      host.innerHTML = "";
    };
  }, [width, height]);

  useEffect(() => {
    const bag = bagRef.current;
    if (!bag) {
      return;
    }
    const handle = delayRender(`two-${frame}`);
    const t = frame / fps;
    const open = interpolate(frame, [0, 50], [0.2, 1.4], {
      extrapolateRight: "clamp",
    });
    bag.arcs.forEach((arc, i) => {
      arc.endAngle = Math.PI * open * (0.7 + i * 0.08);
      arc.rotation = t * (0.15 + i * 0.04);
    });
    bag.label.opacity = 0.7 + 0.3 * Math.sin(t * 2);
    bag.two.update();
    requestAnimationFrame(() => continueRender(handle));
  }, [frame, fps]);

  return (
    <AbsoluteFill style={{ backgroundColor: "#14100A" }}>
      <div ref={hostRef} style={{ width: "100%", height: "100%" }} />
    </AbsoluteFill>
  );
};
