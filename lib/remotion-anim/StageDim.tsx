import React from 'react';

/** Dim and optionally blur non-hero layers for staging. */
export const StageDim: React.FC<{
  children: React.ReactNode;
  /** 0 = full hero bright, 1 = fully staged-down */
  amount?: number;
  blurPx?: number;
  style?: React.CSSProperties;
}> = ({ children, amount = 0.35, blurPx = 0, style }) => {
  const a = Math.max(0, Math.min(1, amount));
  return (
    <div
      style={{
        position: 'absolute',
        inset: 0,
        opacity: 1 - a * 0.45,
        filter: blurPx > 0 ? `blur(${blurPx * a}px)` : undefined,
        ...style,
      }}
    >
      {children}
    </div>
  );
};

/** Soft radial spotlight toward the hero. */
export const StageSpot: React.FC<{
  amount?: number;
  at?: string;
}> = ({ amount = 0.35, at = '50% 45%' }) => {
  const a = Math.max(0, Math.min(1, amount));
  if (a < 0.02) return null;
  return (
    <div
      style={{
        position: 'absolute',
        inset: 0,
        pointerEvents: 'none',
        background: `radial-gradient(ellipse at ${at}, transparent 28%, rgba(20,14,10,${0.35 * a}) 100%)`,
        zIndex: 25,
      }}
    />
  );
};
