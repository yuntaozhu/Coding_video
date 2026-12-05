# remotion-sim-bake

`look: sim_bake` with **@dimforge/rapier3d-compat**.

```bash
npm install
npm run bake    # writes public/sim.json
npm run studio
```

Rapier runs only in `bake.mjs` (fixed timestep). Remotion reads each frame's poses from JSON. Never step the world inside Remotion workers.

Pipeline gate expects `artifacts/sim.json` or frames under `artifacts/sim_frames` / `public/sim` for project films. This example keeps the bake next to the composition for a self-contained demo.
