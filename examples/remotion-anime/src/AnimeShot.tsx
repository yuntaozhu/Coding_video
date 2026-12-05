import anime from "animejs";
import React, { useLayoutEffect, useMemo, useRef } from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";

/**
 * look: remotion_2d
 * anime.js timeline sampled by frame. No autoplay during render.
 */
export const AnimeShot: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const titleRef = useRef<HTMLDivElement>(null);
  const pillRef = useRef<HTMLDivElement>(null);

  const anim = useMemo(() => {
    return anime.timeline({
      autoplay: false,
      easing: "easeOutExpo",
    });
  }, []);

  useLayoutEffect(() => {
    const title = titleRef.current;
    const pill = pillRef.current;
    if (!title || !pill) {
      return;
    }
    anim.children = [];
    anime.set(title, { translateY: 48, opacity: 0 });
    anime.set(pill, { scaleX: 0, opacity: 0 });
    anim
      .add({
        targets: title,
        translateY: 0,
        opacity: 1,
        duration: 700,
      })
      .add(
        {
          targets: pill,
          scaleX: 1,
          opacity: 1,
          duration: 900,
        },
        280,
      );
  }, [anim]);

  useLayoutEffect(() => {
    anim.seek((frame / fps) * 1000);
  }, [frame, fps, anim]);

  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#0c1018",
        justifyContent: "center",
        alignItems: "center",
      }}
    >
      <div
        ref={titleRef}
        style={{
          color: "#f3ecdf",
          fontFamily: "Georgia, serif",
          fontSize: 52,
          marginBottom: 28,
        }}
      >
        anime.js · seek(ms)
      </div>
      <div
        ref={pillRef}
        style={{
          width: 420,
          height: 10,
          background: "#ffd777",
          transformOrigin: "left center",
        }}
      />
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
        暂停时间线 · 与 Blender hold_for_matchcut 交接
      </div>
    </AbsoluteFill>
  );
};
