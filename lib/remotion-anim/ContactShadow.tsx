import React from 'react';

/**
 * Independent elliptical contact shadow (not box-shadow).
 * lift 0 = planted; 1 = airborne (wider, lighter).
 */
export const ContactShadow: React.FC<{
  left: number | string;
  top?: number | string;
  bottom?: number | string;
  width: number;
  /** 0 planted → 1 airborne */
  lift?: number;
  opacity?: number;
  zIndex?: number;
}> = ({
  left,
  top,
  bottom,
  width,
  lift = 0,
  opacity = 0.42,
  zIndex = 3,
}) => {
  const liftClamped = Math.max(0, Math.min(1, lift));
  const scale = 1 + 0.7 * liftClamped;
  const op = opacity * (1 - 0.55 * liftClamped);
  const h = Math.max(18, width * 0.14);

  return (
    <div
      style={{
        position: 'absolute',
        left,
        top,
        bottom,
        width,
        height: h,
        marginLeft: typeof left === 'number' ? 0 : undefined,
        borderRadius: '50%',
        background: `radial-gradient(ellipse at center, rgba(42,33,24,${op}) 0%, rgba(42,33,24,0) 70%)`,
        transform: `scale(${scale}, ${1 + liftClamped * 0.15})`,
        transformOrigin: '50% 50%',
        filter: 'blur(2px)',
        pointerEvents: 'none',
        zIndex,
      }}
    />
  );
};
