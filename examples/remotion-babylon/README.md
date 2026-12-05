# remotion-babylon

A 3 second Remotion shot with `look: babylon_3d`.

From this directory:

```bash
npm install
npm run studio
```

Babylon builds a lit sphere and ground. Orbit and bounce come from `useCurrentFrame()` / `frame / fps`. The scene calls `scene.render()` once per Remotion frame (plus a follow-up `requestAnimationFrame` flush). Do not use `engine.runRenderLoop` for picture motion.

Headless Chrome sometimes returns an empty WebGL buffer. The composition keeps a CSS sphere on the same frame maths as a visible fallback when WebGL init fails; Studio with a GPU should show the Babylon canvas.

Prefer Three.js / R3F (`examples/remotion-three`, `look: remotion_3d`) for most AI-written WebGL. Use Babylon when you need denser PBR or its built-in particle / lighting stack inside Remotion.

Film-grade characters and glass stay on Blender (`offline_clip`). Maths and formula morphs stay on Manim (`offline_clip`). See `.cursor/skills/render-layers/SKILL.md`.
