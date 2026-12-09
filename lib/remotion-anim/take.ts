/**
 * Take / double-take amount curve (animeStudio-style notice whip).
 * Returns 0..1 look intensity for head/eye yaw mix.
 */
export type TakeOpts = {
  /** local frame when take starts */
  at?: number;
  hold?: number;
  snap?: number;
  holdAfter?: number;
  settle?: number;
  double?: boolean;
};

const DEFAULTS = {
  at: 0,
  hold: 6,
  snap: 4,
  holdAfter: 8,
  settle: 10,
};

export function takeAmount(localFrame: number, opts: TakeOpts = {}): number {
  const at = opts.at ?? DEFAULTS.at;
  const hold = opts.hold ?? DEFAULTS.hold;
  const snap = opts.snap ?? DEFAULTS.snap;
  const holdAfter = opts.holdAfter ?? DEFAULTS.holdAfter;
  const settle = opts.settle ?? DEFAULTS.settle;
  const t = localFrame - at;
  if (t < 0) return 0;

  let cursor = 0;
  const phases: { dur: number; from: number; to: number }[] = [
    { dur: hold, from: 0, to: 0 },
    { dur: snap, from: 0, to: 1 },
    { dur: holdAfter, from: 1, to: 1 },
  ];
  if (opts.double) {
    phases.push(
      { dur: Math.max(2, Math.floor(snap * 0.75)), from: 1, to: 0.35 },
      { dur: snap, from: 0.35, to: 1 },
      { dur: Math.max(4, Math.floor(holdAfter * 0.6)), from: 1, to: 1 },
    );
  }
  phases.push({ dur: settle, from: phases[phases.length - 1].to, to: 0.15 });

  for (const p of phases) {
    if (t < cursor + p.dur) {
      const u = p.dur <= 0 ? 1 : (t - cursor) / p.dur;
      return p.from + (p.to - p.from) * smooth(u);
    }
    cursor += p.dur;
  }
  return 0.15;
}

function smooth(u: number): number {
  const x = Math.max(0, Math.min(1, u));
  return x * x * (3 - 2 * x);
}
