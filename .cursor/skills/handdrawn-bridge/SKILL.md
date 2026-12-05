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
2. Lock visual style in `design.md` (palette, line weight, cast silhouettes).
3. Generate illustrated beats / loops with `story-to-handdrawn-video` or `anidoodle`.
4. Place stills/clips in `projects/<name>/public/`; compose in Remotion or HyperFrames.
5. Voice via toolkit `voiceover.py`; music via toolkit tools; `qc.py --render --fix`.

## Do not

- Do not vendor those skill trees into this git repo.
- Do not skip design.md / copy_lint for on-screen Chinese or English.
- Do not start drawing before the story spine is approved.
