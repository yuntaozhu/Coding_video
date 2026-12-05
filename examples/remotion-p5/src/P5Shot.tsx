import p5 from "p5";
import React, { useEffect, useRef } from "react";
import {
  AbsoluteFill,
  continueRender,
  delayRender,
  random,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

/**
 * look: remotion_2d
 * Creative-coding sketch. One redraw per Remotion frame (no p5 loop).
 */
export const P5Shot: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const hostRef = useRef<HTMLDivElement>(null);
  const sketchRef = useRef<p5 | null>(null);

  useEffect(() => {
    const host = hostRef.current;
    if (!host) {
      return;
    }
    const handle = delayRender("p5-init");
    let cancelled = false;

    const sketch = (s: p5) => {
      s.setup = () => {
        s.createCanvas(width, height);
        s.noLoop();
        if (!cancelled) {
          continueRender(handle);
        }
      };
      s.draw = () => {
        // drawn explicitly from Remotion frame effect
      };
    };

    const instance = new p5(sketch, host);
    sketchRef.current = instance;

    return () => {
      cancelled = true;
      instance.remove();
      sketchRef.current = null;
      host.innerHTML = "";
    };
  }, [width, height]);

  useEffect(() => {
    const s = sketchRef.current;
    if (!s) {
      return;
    }
    const handle = delayRender(`p5-${frame}`);
    const t = frame / fps;
    s.background(12, 16, 24);
    s.noFill();
    for (let i = 0; i < 36; i++) {
      const seed = random(`p5-ring-${i}`);
      const r = 40 + seed * 420 + Math.sin(t * 2 + seed * 6) * 18;
      s.stroke(90 + seed * 140, 180, 255, 120 + seed * 80);
      s.strokeWeight(1 + seed * 2);
      s.ellipse(width / 2, height / 2, r, r * (0.55 + seed * 0.35));
    }
    s.fill(243, 236, 223);
    s.noStroke();
    s.textAlign(s.CENTER, s.CENTER);
    s.textSize(42);
    s.text("p5 · 帧上素描", width / 2, height - 90);
    s.redraw();
    requestAnimationFrame(() => continueRender(handle));
  }, [frame, fps, width, height]);

  return (
    <AbsoluteFill style={{ backgroundColor: "#0c1018" }}>
      <div ref={hostRef} style={{ width: "100%", height: "100%" }} />
    </AbsoluteFill>
  );
};
