# AI-first Remotion building blocks (kickstart inventory)

Inspired by community kickstarts (`claude-remotion-kickstart`). **Use toolkit
components first**, then remocn / Elements. Do not vendor a parallel template tree.

## Prefer toolkit `lib/components`

| Need | Use |
|------|-----|
| Title / label | `Label`, theme title scenes in templates |
| Split demo | `SplitScreen`, `OffthreadVideo` |
| Presenter | `NarratorPiP` |
| Brand corner | `LogoWatermark` |
| Atmosphere | `AnimatedBackground`, `Vignette` |
| Charts / stats | `LineChart`, `BarChart`, `Counter`, `SplitBar` |
| Product UI | `Stage`, `Cursor`, synthetic screens |
| Terminal | `Terminal`, `TerminalSession` |
| Captions | toolkit captions JSON + Remotion `<Captions>` / `remotion-captions` skill |
| Scene change | hard `wipe` / `lib/transitions` by act |
| Beat energy | `lib/audio/features.ts` + `tools/audio_features.py` |

## JS stacks (optional, per-project)

Tag `look` on `artifacts/scene_plan.json`. Copy the example; do not add these to default templates. Routing: `.cursor/skills/render-layers/SKILL.md`. Host check: `uv run tools/render_engines_doctor.py`.

| Need | look | Example |
|------|------|---------|
| Web 3D + Bloom / SDF text | `remotion_3d` | `examples/remotion-three` (Three + R3F + drei + troika) |
| Heavier PBR in Remotion | `babylon_3d` | `examples/remotion-babylon` |
| Dense 2D particles / HUD | `pixi_2d` | `examples/remotion-pixi` |
| Rigid-body collapse (baked) | `sim_bake` | `examples/remotion-sim-bake` (`npm run bake`) |
| AE / IconScout Lottie | `remotion_2d` | `examples/remotion-lottie` (`@remotion/lottie`) |
| Existing GSAP timeline | `remotion_2d` | `examples/remotion-gsap` (`timeline.seek(frame/fps)`) |
| Creative coding sketch | `remotion_2d` | `examples/remotion-p5` |
| Existing anime.js timeline | `remotion_2d` | `examples/remotion-anime` (`anim.seek(ms)`) |
| HUD / map overlay | `remotion_2d` | `examples/remotion-konva` |
| Flat pseudo-3D mark | `remotion_2d` | `examples/remotion-zdog` |
| Vector chalkboard | `remotion_2d` | `examples/remotion-two` |
| Custom D3 curve | `remotion_2d` | `examples/remotion-d3`（普通柱线优先 `DataChart`） |
| Bezier stroke art | `remotion_2d` | `examples/remotion-paper` |
| Flat SVG mark | `remotion_2d` | `examples/remotion-svg`（挤出片用 `blender-ident`） |
| Chalk / rough strokes | `remotion_2d` | `examples/remotion-rough` |
| Code kick / pad WAV | (audio bake) | `examples/tone-offline` (`npm run bake`) → `addmusic` / `audio_features` |
| Film 3D / maths clip | `offline_clip` | `tools/blender_render.py` / `tools/manim_render.py` |
| Blender → JS handoff | (crosswalk) | `lib/production/look_crosswalk.json` · `examples/blender-remotion-handoff` |

Hard rules: `useCurrentFrame()` only; no `useFrame`, no `runRenderLoop`, no live `Tone.Transport`, no Rapier step in render workers, no `gsap.ticker` / `tl.play()` / anime autoplay during render. `tools/frame_purity.py` enforces the clock/random bans. Pair Blender presets with looks via `uv run tools/look_crosswalk.py`.

## Official / optional

| Need | Path |
|------|------|
| Markup / springs | `/remotion-markup`, `motion-craft.md` |
| Captions skill | `.agents/skills/remotion-captions` |
| Ready components | `remocn-bridge` / `/remotion-elements` |
| Maps | `/remotion-maps` |
| Lottie | `examples/remotion-lottie` or `npx remotion add @remotion/lottie` |
| Docs lookup | `/remotion-docs` or `https://www.remotion.dev/docs/<page>.md` |

## Composition starter shape

Keep props parametric (title, accent, beats) so jobs can re-render variants:

```tsx
export const PromoProps = {
  title: "…",
  accent: "#…",
  beats: [{ t: 0, label: "hook" }],
} as const;
```

Voice, music, brands, and `qc.py` stay in the toolkit. Kickstart folders do not replace them.
