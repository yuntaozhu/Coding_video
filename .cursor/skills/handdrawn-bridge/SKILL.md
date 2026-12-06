---
name: "handdrawn-bridge"
description: "2D illustrated / doodle animation films via story-to-handdrawn-video and anidoodle; script first via screenwriting-bridge, finish in Remotion + toolkit QC."
---

# Handdrawn bridge

Lane **1: Generate**. Use for **2D animation / storybook / doodle films** when full Blender character film is too heavy.

Upstream:

- https://github.com/gnipbao/story-to-handdrawn-video
- https://github.com/alexgreensh/anidoodle

## Install

```bash
npx skills add gnipbao/story-to-handdrawn-video -y --agent cursor
npx skills add alexgreensh/anidoodle -y --agent cursor
```

On this checkout: `.agents/skills/anidoodle` and `.agents/skills/story-to-handdrawn-video`.

## Production loop (film / animation)

1. Script spine via `dramatron-bridge` / `screenwriting-bridge` (logline hierarchy → `PLAN.md` / Fountain).
2. After directing: `set-engine --shot SH-00N --engine handdrawn` → `engines` writes `handdrawn_shots.md`.
3. Lock visual style in `design.md` (palette, line weight, cast silhouettes).
4. Generate illustrated beats / loops with `story-to-handdrawn-video` or `anidoodle` (`storyboard_prompts.md`).
5. Place stills/clips in `projects/<name>/public/`; compose in Remotion or HyperFrames.
6. Voice via toolkit `voiceover.py` (`audio-scenes` → `sync-vo`); `qc.py --render --fix`.

## Do not

- Do not vendor those skill trees into this git repo.
- Do not skip design.md / copy_lint for on-screen Chinese or English.
- Do not start drawing before the story spine is approved.
