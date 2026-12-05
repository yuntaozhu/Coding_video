import { Application, Container, Graphics, Text } from "pixi.js";
import React, { useEffect, useRef, useState } from "react";
import {
  AbsoluteFill,
  continueRender,
  delayRender,
  random,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

type Bag = {
  app: Application;
  dots: Graphics[];
  label: Text;
};

/**
 * look: pixi_2d
 * Dense 2D particles / HUD motion. Pose from useCurrentFrame only.
 * Prefer toolkit DataChart for simple bars; use Pixi for thousands of sprites.
 */
export const PixiShot: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const hostRef = useRef<HTMLDivElement>(null);
  const bagRef = useRef<Bag | null>(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    const host = hostRef.current;
    if (!host) {
      return;
    }
    const handle = delayRender("pixi-init");
    let cancelled = false;
    const app = new Application();

    (async () => {
      await app.init({
        width,
        height,
        background: "#0c1018",
        antialias: true,
        preference: "webgl",
      });
      if (cancelled) {
        app.destroy(true);
        return;
      }
      host.appendChild(app.canvas);

      const root = new Container();
      app.stage.addChild(root);

      const dots: Graphics[] = [];
      for (let i = 0; i < 120; i++) {
        const g = new Graphics();
        const seed = random(`pixi-dot-${i}`);
        const r = 2 + seed * 4;
        g.circle(0, 0, r);
        g.fill(seed > 0.7 ? 0xffd777 : 0x5ab8ff);
        root.addChild(g);
        dots.push(g);
      }

      const label = new Text({
        text: "Pixi · 粒子场",
        style: {
          fill: 0xf3ecdf,
          fontSize: 42,
          fontFamily: "Georgia, serif",
        },
      });
      label.anchor.set(0.5);
      label.x = width / 2;
      label.y = height - 90;
      root.addChild(label);

      bagRef.current = { app, dots, label };
      setReady(true);
      continueRender(handle);
    })().catch((err) => {
      console.error(err);
      continueRender(handle);
    });

    return () => {
      cancelled = true;
      bagRef.current = null;
      setReady(false);
      app.destroy(true);
      host.innerHTML = "";
    };
  }, [width, height]);

  useEffect(() => {
    const bag = bagRef.current;
    if (!bag || !ready) {
      return;
    }
    const handle = delayRender(`pixi-frame-${frame}`);
    const t = frame / fps;
    bag.dots.forEach((g, i) => {
      const seed = random(`pixi-dot-${i}`);
      const orbit = 180 + seed * 420;
      const a = t * (0.6 + seed) + seed * Math.PI * 2;
      g.x = width / 2 + Math.cos(a) * orbit * (0.35 + seed * 0.65);
      g.y = height / 2 + Math.sin(a * 1.15) * orbit * 0.45;
      g.alpha = 0.35 + seed * 0.55;
    });
    bag.label.alpha = 0.75 + 0.25 * Math.sin(t * 3);
    bag.app.render();
    requestAnimationFrame(() => {
      bag.app.render();
      continueRender(handle);
    });
  }, [frame, fps, width, height, ready]);

  return (
    <AbsoluteFill style={{ backgroundColor: "#0c1018" }}>
      <div ref={hostRef} style={{ width: "100%", height: "100%" }} />
    </AbsoluteFill>
  );
};
