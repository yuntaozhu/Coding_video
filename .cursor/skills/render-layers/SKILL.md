---
name: render-layers
description: "Choose a picture look and JS/Python engine: Three, R3F, Babylon, Pixi, Rapier bake, Tone offline, Blender, or Manim."
---

# Render layers

Read this before adding WebGL, Pixi, physics, Tone, offline 3D, or audio-reactive shots. The picture runtime stays one of `remotion`, `openmotion`, `hyperframes`, `ffmpeg`. Libraries below are producers or in-composition stacks. They are not new `render_runtime` values.

## Contract

Bake anything that needs the previous frame, a clock, live Transport, or a physics integrator. Remotion only samples `frame / fps` (or a JSON row). Parallel frame workers make `useFrame()`, `runRenderLoop`, live `Tone.Transport`, and in-render Rapier steps flicker.

Forbidden in picture source under `remotion/src`, `src`, and `lib` (not `playwright/`, `tests/`, `*.test.*`):

- `Date.now()` / `performance.now()` / `Math.random()` / `random(null)`
- R3F `useFrame(`
- Babylon `runRenderLoop(`
- Stepping Rapier / Matter inside Remotion (bake first)

Use `random('seed')` from `remotion`. Compose gate runs `tools/frame_purity.py` when `render_runtime` is `remotion`.

```bash
uv run tools/render_engines_doctor.py
```

## Engine map (JS first)

| Library | Role | look / path | Sample |
|---------|------|-------------|--------|
| **Three.js** | Default Web 3D; best LLM hit rate for shaders/particles | `remotion_3d` | `examples/remotion-three` |
| **R3F + drei + postprocessing + troika** | Declarative Three; SDF text; Bloom | `remotion_3d` | same |
| **Babylon.js** | Heavier PBR / game-class lighting in Remotion | `babylon_3d` | `examples/remotion-babylon` |
| **PixiJS** | Dense 2D particles / HUD clouds | `pixi_2d` | `examples/remotion-pixi` |
| **Rapier (`rapier3d-compat`)** | Offline rigid-body bake → JSON | `sim_bake` | `examples/remotion-sim-bake` (`npm run bake`) |
| **Tone.js** | Offline hits/pads → WAV (Node OfflineAudioContext; browser `Tone.Offline`) | audio bake | `examples/tone-offline` then `audio_features.py` / `addmusic.py` |
| **@remotion/lottie** | AE / IconScout motion marks | `remotion_2d` | `examples/remotion-lottie` |
| **GSAP** | Legacy timeline seeked by frame | `remotion_2d` | `examples/remotion-gsap` |
| **p5.js** | Creative-coding sketch redraw | `remotion_2d` | `examples/remotion-p5` |
| **anime.js** | Legacy anime timeline seek | `remotion_2d` | `examples/remotion-anime` |
| **Konva** | HUD rings / map callouts | `remotion_2d` | `examples/remotion-konva` |
| **Zdog** | Flat pseudo-3D marks | `remotion_2d` | `examples/remotion-zdog` |
| **Two.js** | Vector chalkboard / glyphs | `remotion_2d` | `examples/remotion-two` |
| **D3** | Custom scales / paths | `remotion_2d` | `examples/remotion-d3`（bars → toolkit charts） |
| **Paper.js** | Bezier / compound strokes | `remotion_2d` | `examples/remotion-paper` |
| **SVG.js** | Flat mark animation | `remotion_2d` | `examples/remotion-svg` |
| **rough.js** | Chalk / sketch strokes | `remotion_2d` | `examples/remotion-rough`（seed from frame） |
| **Blender (`bpy`)** | Film-grade offline 3D | `offline_clip` | `tools/blender_render.py` |
| **Manim** | Maths / formula morphs | `offline_clip` | `tools/manim_render.py` |

**Association (JS ↔ Blender):** `lib/production/look_crosswalk.json` · `uv run tools/look_crosswalk.py [--check] [--project …]` · also validated inside `render_engines_doctor.py`. Recipe: `examples/blender-remotion-handoff`. Handoff presets include `mark_plate_lock`, `ident_dark_stage`, `ident_key_hit`, `board_to_remotion`, `chalk_stroke_draw`, `hud_screen_lock`, `gis_aerial_overview`→`gis_to_remotion_pull`, `hold_for_matchcut`, `point_to_hud`.

Also documented (clip in, do not vendor as runtime): **Motion Canvas** → Remotion/`file` (`docs/cursor-ecosystem.md`). Prefer toolkit charts over raw D3 for ordinary bars. Prefer Remotion springs over GSAP/anime unless a shot already depends on that timeline (`seek`, never `play()` / ticker in workers).

## Choose the editor

| Need | Route | Boundary |
|------|-------|----------|
| Standard authored code video, product UI, charts, or a multi-scene story | **Remotion (default)** | Keep the project editable and frame-driven here |
| Reference remake, toolkit template adaptation, or human Studio polish | **OpenMotion (optional)** | Use only for those Studio tasks; it is not the default code-video engine |
| HTML/CSS/SVG title cards, lower-thirds, or layout motion | **HyperFrames (optional)** | Keep it to title and layout clips, not full product UI or story composition |
| Human/agent multitrack collaboration | **Pireel / OpenChatCut (optional, external)** | Keep their apps and MCPs outside the core toolkit |

## Return to the shared pipeline

Keep the toolkit's brand, approved voiceover, captions, and scene timing as the source of truth. Before a gated
compose, set the same `render_runtime` in `project.json` and `pipeline.yaml`: use the engine that owns the final
composition, or `ffmpeg` when finished clips are joined. Do not silently change the lock. For mixed-engine clips,
use the shared FFmpeg concat path, then run `qc.py --render <master.mp4> --fix`, inspect the final contact sheet,
and record `artifacts/render_review.json` against the exact loudnorm master after an actual watch-through before
`pipeline_gate.py --stage complete`. The editor bridges below link back to this contract.

### When to pick which

1. UI / charts / synthetic screens → `remotion_2d` (`lib/components`).
2. Web 3D in composition → Three/R3F (`remotion_3d`); Babylon only if PBR needs it (`babylon_3d`).
3. Thousands of 2D sprites → Pixi (`pixi_2d`); simple charts stay `DataChart`.
4. Collapse / stack / bounce → bake Rapier (`sim_bake`); never step in-render.
5. Short code-defined kick/pad → Tone / OfflineAudioContext bake; full beds stay ACE-Step (`music_gen.py`).
6. AE Lottie mark → `@remotion/lottie`; existing GSAP → seek from frame; new motion → Remotion springs.
7. Characters / glass / volume → Blender; proofs / LaTeX → Manim.

## look values

- `remotion_2d` · `remotion_3d` · `babylon_3d` · `pixi_2d` · `sim_bake` · `offline_clip` · `shader_bg`

`visual_mode` stays the plate/code split. Bloom/DoF/grain stay on 3D looks only.

## Audio then picture

```bash
uv sync --extra audio
uv run tools/audio_features.py --input bed.wav --fps 30 --out projects/<name>/artifacts/audio_features.json
```

Read with `lib/audio/features.ts` `energyAt`. Missing rows stay silent.

## Not default template deps

Do not add these stacks to `templates/sprint-review` or `product-demo` `package.json`. Copy the matching example into a project that needs that look. Still avoided as defaults: `cannon-es` (use Rapier bake), Scribbletune, `seedrandom`, Essentia, ShaderPark, Meyda, Pixi/GSAP/Lottie in every template.
