# remotion-p5

`look: remotion_2d` with **p5.js**, redrawn from `useCurrentFrame()`.

```bash
npm install
npm run studio
```

Pairs with Blender `remotion_handoff_desk` + `remotion_match_bone` when a character plate sits under the sketch (see `lib/production/look_crosswalk.json`). Do not call `draw()` on its own clock — Remotion owns the frame.
