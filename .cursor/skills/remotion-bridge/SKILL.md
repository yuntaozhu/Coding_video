---
name: "remotion-bridge"
description: "Primary Remotion path in Cursor for agent-video-toolkit: official API skills, toolkit components, Studio, render and QC. Use when making or editing Remotion videos."
---

# Remotion bridge (start here)

Remotion is the default picture engine in this toolkit. Prefer it over HyperFrames for product UI, charts, multi-scene stories and `TerminalSession`.

## Skill sources (read in this order)

1. **Toolkit conventions**: `.claude/skills/remotion/SKILL.md` (components, transitions, `OffthreadVideo`)
2. **Motion craft**: `.claude/skills/remotion/motion-craft.md` (30fps timings shared with HyperFrames feel)
3. **Iteration protocol**: `.cursor/skills/openmontage-patterns/remotion-iteration-protocol.md`
4. **Kickstart inventory**: `.claude/skills/remotion/kickstart-inventory.md` (AI-first blocks → toolkit components)
5. **Official API router**: `.claude/skills/remotion-official/SKILL.md` (synced from remotion-dev/skills)
6. **Live skills** (already under `.agents/skills/remotion-*` here): refresh with  
   `npx remotion skills update` inside a Remotion project, or `npx skills add remotion-dev/skills`.

## Docs for agents (not MCP)

The hosted **Remotion MCP was shut down (2026-10)**. Do **not** add `remotion-documentation` MCP.

- Prefer `/remotion-docs` (skill) or fetch `https://www.remotion.dev/docs/<page>.md`
- Or append `.md` to any docs URL / `Accept: text/markdown`
- Copy-as-Markdown on doc pages is first-class

## Project entry points

| Goal | Path |
|------|------|
| Zero-cloud sample | `examples/hello-world` → `npm run studio` / `npm run render` |
| New toolkit project | `.cursor/skills/video` → `.claude/commands/video.md` |
| Story film stubs | `dramatron_scaffold.py engines` → `artifacts/engines/remotion/` + `register.snippet.tsx` |
| Templates | `templates/sprint-review`, `product-demo`, `howto`, `ds-release-notes`, … |
| Shared UI | `lib/components/` (`Stage`, `Cursor`, charts, …) |

Story / animation: after directing, `set-engine --shot SH-00N --engine remotion` (or blender), then copy
`artifacts/engines/remotion/` into the Remotion `src/` and register the composition. Replace placeholder
cards with real motion one shot per Studio turn.

## Cursor production loop (short iteration)

1. Open Studio and leave it running: `npm run studio` / `npx remotion studio`.
2. Edit **one** scene or motion parameter (config or React).
3. Preview in Studio (in / mid / out). Natural-language tweak → code → preview again.
4. Markup guidance: `/remotion-markup` or `remotion-official`.
5. Voice via toolkit `generate-voiceover` / `voiceover.py`; sync with `docs/timing.md`.
6. `uv run tools/copy_lint.py` on on-screen text.
7. Only after scenes pass Studio taste: `npm run render`.
8. `uv run tools/qc.py --render <mp4> [--fix]` + `pipeline_gate` from the toolkit root.

## Hard rules

- Use `OffthreadVideo` and `Audio` from `remotion`, never a raw HTML `<video>`.
- Templates stay on toolkit media APIs unless a feature needs `@remotion/media`.
- Design: `.claude/skills/video-design/`; scene review: `.cursor/skills/scene-review`.
- Do not replace toolkit brands/QC with a second Remotion-only stack.
- Tag `visual_mode` on each `scene_plan` scene: `code_motion` | `generated_plate` | `hybrid`.
- Set optional `look` before picking a 3D or shader stack. Read `.cursor/skills/render-layers/SKILL.md`.
- Web stacks in Remotion: Three/R3F → `remotion_3d`; Babylon → `babylon_3d`; Pixi → `pixi_2d`; Rapier bake → `sim_bake`; Lottie/GSAP/p5/anime → `remotion_2d`. See `kickstart-inventory.md` and `examples/remotion-*`.
- Blender↔JS association: `lib/production/look_crosswalk.json` / `uv run tools/look_crosswalk.py` / `examples/blender-remotion-handoff`.
- Offline audio via `examples/tone-offline` (Node bake or browser `Tone.Offline` → WAV). No live `Tone.Transport` in frame render.
- GSAP/anime only as seek-from-frame; never ticker / autoplay in workers.
- Picture code is a function of `useCurrentFrame()`. `tools/frame_purity.py` rejects clocks, `Math.random()`, `useFrame(`, `random(null)`, and `runRenderLoop(`.
- Bloom / DoF / grain stay on 3D looks. Engine readiness: `uv run tools/render_engines_doctor.py`.
- Need ready-made Remotion components or a storyboard with shadcn installs? See `remocn-bridge`.
- Need Pexels stock or an AI review-render loop? See `superpowers-bridge` (prefer toolkit TTS/music here).
