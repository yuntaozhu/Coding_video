import * as d3 from "d3";
import React, { useMemo } from "react";
import {
  AbsoluteFill,
  interpolate,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

const RAW = [12, 28, 19, 41, 33, 52, 47, 61];

/**
 * look: remotion_2d
 * D3 for scales/line generator only. Prefer toolkit DataChart for brand bars.
 */
export const D3Shot: React.FC = () => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const progress = interpolate(frame, [0, 70], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const { path, dots, yTicks } = useMemo(() => {
    const margin = { top: 120, right: 80, bottom: 140, left: 100 };
    const innerW = width - margin.left - margin.right;
    const innerH = height - margin.top - margin.bottom;
    const x = d3.scaleLinear().domain([0, RAW.length - 1]).range([0, innerW]);
    const y = d3.scaleLinear().domain([0, 70]).range([innerH, 0]);
    const line = d3
      .line<number>()
      .x((_, i) => x(i))
      .y((d) => y(d))
      .curve(d3.curveCatmullRom.alpha(0.5));
    const full = line(RAW) ?? "";
    const dots = RAW.map((d, i) => ({
      cx: margin.left + x(i),
      cy: margin.top + y(d),
      r: 6,
    }));
    const yTicks = y.ticks(5).map((v) => ({
      v,
      y: margin.top + y(v),
    }));
    return {
      path: full,
      dots,
      yTicks,
      margin,
      innerW,
    };
  }, [width, height]);

  const pathLen = 1800;
  const dash = pathLen * (1 - progress);

  return (
    <AbsoluteFill style={{ backgroundColor: "#0c1018" }}>
      <svg width={width} height={height}>
        {yTicks.map((t) => (
          <g key={t.v}>
            <line
              x1={100}
              x2={width - 80}
              y1={t.y}
              y2={t.y}
              stroke="#1e2a3a"
              strokeWidth={1}
            />
            <text x={70} y={t.y + 5} fill="#6a7a90" fontSize={18} textAnchor="end">
              {t.v}
            </text>
          </g>
        ))}
        <path
          d={path}
          fill="none"
          stroke="#5ab8ff"
          strokeWidth={4}
          strokeDasharray={pathLen}
          strokeDashoffset={dash}
          transform="translate(100,120)"
        />
        {dots.map((d, i) => (
          <circle
            key={i}
            cx={d.cx}
            cy={d.cy}
            r={d.r}
            fill={i === dots.length - 1 ? "#ffd777" : "#5ab8ff"}
            opacity={progress > i / dots.length ? 1 : 0.15}
          />
        ))}
        <text
          x={width / 2}
          y={height - 72}
          textAnchor="middle"
          fill="#f3ecdf"
          fontSize={42}
          fontFamily="Georgia, serif"
        >
          D3 · 帧上曲线
        </text>
      </svg>
    </AbsoluteFill>
  );
};
