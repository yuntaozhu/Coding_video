---
name: "handdrawn-bridge"
description: "Illustrated / doodle story films via story-to-handdrawn-video and anidoodle; composites finish in Remotion or toolkit QC."
---

# Handdrawn bridge

Lane **1: Generate**. Use for storybook / doodle explainers (e.g. education brands) when full Blender character film is too heavy.

Upstream:

- https://github.com/gnipbao/story-to-handdrawn-video
- https://github.com/alexgreensh/anidoodle

## Install

```bash
npx skills add gnipbao/story-to-handdrawn-video
npx skills add alexgreensh/anidoodle
```

On this checkout: `.agents/skills/anidoodle` and `.agents/skills/story-to-handdrawn-video`.

## Production loop

1. Script via `screenwriting-bridge` or toolkit PLAN.
2. Generate illustrated beats / loops with the installed skills.
3. Place stills/clips in `projects/<name>/public/`; compose in Remotion or HyperFrames.
4. Voice via toolkit `voiceover.py`; `qc.py --render --fix`.

## Do not

- Do not vendor those skill trees into this git repo.
- Do not skip design.md / copy_lint for on-screen Chinese or English.
