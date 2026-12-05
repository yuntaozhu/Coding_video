# remotion-pixi

A 3 second Remotion shot with `look: pixi_2d`.

```bash
npm install
npm run studio
```

PixiJS draws a seeded particle field. Positions come from `useCurrentFrame()` / `random('pixi-dot-N')`. Call `app.render()` once per Remotion frame.

Use Pixi for dense 2D particles or HUD clouds. Prefer toolkit `LineChart` / `BarChart` for ordinary data cards. See `.cursor/skills/render-layers/SKILL.md`.
