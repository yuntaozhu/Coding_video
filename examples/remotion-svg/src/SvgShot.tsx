import { SVG } from "@svgdotjs/svg.js";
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
  draw: ReturnType<typeof SVG>;
  ring: ReturnType<ReturnType<typeof SVG>["circle"]>;
  slash: ReturnType<ReturnType<typeof SVG>["line"]>;
};

/**
 * look: remotion_2d
 * SVG.js mark. No timeline.play() — seek style from frame.
 */
export const SvgShot: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const hostRef = useRef<HTMLDivElement>(null);
  const bagRef = useRef<Bag | null>(null);

  useEffect(() => {
    const host = hostRef.current;
    if (!host) {
      return;
    }
    const handle = delayRender("svg-init");
    host.innerHTML = "";
    const draw = SVG().addTo(host).size(width, height);
    draw.rect(width, height).fill("#0c1018");
    const ring = draw
      .circle(280)
      .center(width / 2, height / 2 - 30)
      .fill("none")
      .stroke({ color: "#5AB8FF", width: 8 });
    const slash = draw
      .line(width / 2 - 70, height / 2 + 40, width / 2 + 90, height / 2 - 100)
      .stroke({ color: "#FFD777", width: 14, linecap: "round" });
    draw
      .text("SVG.js · 平面标识")
      .font({ family: "Georgia, serif", size: 42, anchor: "middle" })
      .fill("#F3ECDF")
      .center(width / 2, height - 90);
    bagRef.current = { draw, ring, slash };
    continueRender(handle);
    return () => {
      bagRef.current = null;
      host.innerHTML = "";
    };
  }, [width, height]);

  useEffect(() => {
    const bag = bagRef.current;
    if (!bag) {
      return;
    }
    const handle = delayRender(`svg-${frame}`);
    const t = frame / fps;
    const spin = interpolate(frame, [0, 90], [0, 360], {
      extrapolateRight: "clamp",
    });
    const pulse = 0.92 + 0.08 * Math.sin(t * 3);
    bag.ring.transform({ rotate: spin * 0.35, scale: pulse });
    bag.slash.transform({ rotate: -spin * 0.2 });
    bag.ring.stroke({ opacity: 0.55 + 0.35 * Math.sin(t * 2) });
    requestAnimationFrame(() => continueRender(handle));
  }, [frame, fps]);

  return (
    <AbsoluteFill style={{ backgroundColor: "#0c1018" }}>
      <div ref={hostRef} style={{ width: "100%", height: "100%" }} />
    </AbsoluteFill>
  );
};
