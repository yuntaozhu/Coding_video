---
name: "hyperframes-bridge"
description: "Optional HyperFrames HTML/CSS/SVG video engine beside Remotion: when to use it, how to preview/render, and how to join clips with FFmpeg while keeping toolkit voice and QC."
---

# HyperFrames bridge

Use HyperFrames only for HTML/CSS/SVG title cards, lower-thirds, and layout motion. It is an optional clip renderer, not the default code-video engine or a replacement for full product UI and story composition. Prefer Remotion for product UI, charts, `TerminalSession`, and multi-scene stories.

## Install (once, outside this repo or in a sibling folder)

On this machine: skills under `.agents/skills/hyperframes*` and CLI `npx hyperframes` (verified `0.10.4`).

```bash
npx skills add heygen-com/hyperframes
# or: npx hyperframes skills update
```

Needs Node.js 22.19+ and FFmpeg. Docs: https://github.com/heygen-com/hyperframes

## Production loop

1. Keep narration, brand colours, and QC in this toolkit (`voiceover.py`, `brands/`, `qc.py`).
2. Create or open a HyperFrames project; write seekable scenes (GSAP/CSS/WAAPI).
3. Match timing to `.claude/skills/remotion/motion-craft.md` (30fps defaults adapted from HyperFrames).
4. `npx hyperframes preview` then `npx hyperframes render` to MP4.
5. Join with Remotion body or toolkit job output via FFmpeg concat:

```bash
# list.txt lines: file 'intro.mp4' / file 'body.mp4'
ffmpeg -f concat -safe 0 -i list.txt -c:v libx264 -c:a aac out/joined.mp4
```

6. `uv run tools/qc.py --render out/joined.mp4 --fix`

For runtime locking, preserving toolkit brand/voice/timing, mixed-engine FFmpeg concat, and the final render-review
gate, follow `.cursor/skills/render-layers/SKILL.md`.

## Do not

- Do not replace toolkit TTS with a second voice stack unless the user asks.
- Do not skip `copy_lint` on on-screen HTML text.
- Do not invent HyperFrames APIs; follow its installed skills when present.
- Skills install: `npx skills add heygen-com/hyperframes` → `.agents/skills/hyperframes` (and related).
