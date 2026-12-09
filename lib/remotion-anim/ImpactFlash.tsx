import React from 'react';

/** Full-frame hit flash (knock / sneeze / lock). amount 0–1. */
export const ImpactFlash: React.FC<{ amount: number; color?: string }> = ({
  amount,
  color = '255,236,200',
}) => {
  if (amount <= 0.01) return null;
  return (
    <div
      style={{
        position: 'absolute',
        inset: 0,
        backgroundColor: `rgba(${color},${Math.min(0.55, amount * 0.5)})`,
        pointerEvents: 'none',
        zIndex: 30,
      }}
    />
  );
};
