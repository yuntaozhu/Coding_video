import gsap from "gsap";
import React, { useLayoutEffect, useMemo, useRef } from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";

/**
 * look: remotion_2d
 * GSAP timeline sampled by frame. No ticker / play during render.
 */
export const GsapShot: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const cardRef = useRef<HTMLDivElement>(null);
  const barRef = useRef<HTMLDivElement>(null);

  const timeline = useMemo(() => {
    const tl = gsap.timeline({ paused: true });
    return tl;
  }, []);

  useLayoutEffect(() => {
    const card = cardRef.current;
    const bar = barRef.current;
    if (!card || !bar) {
      return;
    }
    timeline.clear();
    gsap.set(card, { y: 80, opacity: 0, rotate: -4 });
    gsap.set(bar, { scaleX: 0, transformOrigin: "left center" });
    timeline
      .to(card, { y: 0, opacity: 1, rotate: 0, duration: 0.7, ease: "power3.out" }, 0)
      .to(bar, { scaleX: 1, duration: 1.1, ease: "power2.inOut" }, 0.35)
      .to(card, { y: -12, duration: 0.8, ease: "sine.inOut" }, 1.4);
  }, [timeline]);

  useLayoutEffect(() => {
    timeline.seek(frame / fps);
  }, [frame, fps, timeline]);

  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#12161f",
        justifyContent: "center",
        alignItems: "center",
      }}
    >
      <div
        ref={cardRef}
        style={{
          width: 720,
          padding: "48px 56px",
          background: "#1c2433",
          color: "#f3ecdf",
          fontFamily: "Georgia, serif",
          borderLeft: "6px solid #ffd777",
        }}
      >
        <div style={{ fontSize: 48, marginBottom: 28 }}>GSAP · seek(frame)</div>
        <div
          ref={barRef}
          style={{
            height: 10,
            background: "#5ab8ff",
            width: "100%",
          }}
        />
      </div>
      <div
        style={{
          position: "absolute",
          bottom: 72,
          width: "100%",
          textAlign: "center",
          color: "#9aa4b2",
          fontFamily: "Georgia, serif",
          fontSize: 28,
        }}
      >
        暂停时间线 · 每帧取样
      </div>
    </AbsoluteFill>
  );
};
