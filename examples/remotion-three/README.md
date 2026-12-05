# remotion-three

A 3 second Remotion shot with `look: remotion_3d` (Three.js + React Three Fiber + drei).

From this directory:

```bash
npm install
npm run studio
```

The shot uses `@remotion/three`, `@react-three/drei` (`RoundedBox`), `@react-three/postprocessing` (`Bloom`), and `troika-three-text` for the Chinese title. Time is `frame / fps`. The title phase comes from `random('title')`. Prefer this stack for AI-written WebGL; see `.cursor/skills/render-layers/SKILL.md`.

For denser PBR inside Remotion, use `examples/remotion-babylon` (`look: babylon_3d`). Film-grade characters stay on Blender; maths on Manim (`offline_clip`).

Bloom, depth of field, chromatic aberration, and grain belong on `remotion_3d` / `babylon_3d`. A 2D film keeps `FilmGrain` and hard cuts.

Dependencies stay in this example. `templates/sprint-review` and `templates/product-demo` do not gain a Three.js stack.

The title font is a four-glyph subset of Noto Sans SC (SIL Open Font License) at `public/fonts/NotoSansSC-title.ttf`. The license text is `public/fonts/OFL.txt`. Troika loads it through `staticFile`, with the page origin prefixed so the font worker can fetch it.
