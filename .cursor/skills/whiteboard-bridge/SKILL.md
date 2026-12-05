---
name: whiteboard-bridge
description: "YouTube whiteboard-explainer route — kinetic diagrams, data_explainer promise, Manim-optional moviepy boards."
---

# Whiteboard explainer bridge

Ref: https://youtu.be/g0x8YZQsgJY · case notes in
`docs/reference-cases/youtube-documentary-and-whiteboard.md`.

## When to use

Concept / “how it works” shorts. Prefer whiteboard grammar over clay desk clones.

## Steps

1. Copy `templates/whiteboard-explainer` → `projects/<name>`
2. `uv run tools/init_pipeline.py --project projects/<name> --def whiteboard-explainer`
3. Script + MOTION + scene_plan (`delivery_promise: data_explainer`)
4. Optional Manim: `public/manim/<scene_id>.mp4`
5. `templates/whiteboard-explainer/build.py --project projects/<name>`
6. Gates: compose → contact sheet → `qc --fix` → complete

## Hard rules

- Information density mid–high; motion moderate
- Toolkit Manim / Remotion / PIL boards — not a locked SaaS whiteboard API
- Read `openmontage-patterns` taste dials for whiteboard

## External tools (from the YouTube tutorial)

Full matrix: `docs/reference-cases/youtube-documentary-and-whiteboard.md`.

| Default (OSS) | Optional SaaS (pilot only) |
|---------------|----------------------------|
| Manim (`manim_render.py`) + PIL `whiteboard-explainer` build | SpeedPainter MCP `https://api.speedpainter.org/mcp` |
| Toolkit TTS + `qc.py` | Ankon AI MCP (API key / credits) |
| Marker SFX from stock / ACE-Step | Do not replace brand VO/captions permanently |
