---
name: "hyperframes-bridge"
description: "Optional HyperFrames HTML/CSS/SVG video engine beside Remotion: when to use it, how to preview/render, and how to join clips with FFmpeg while keeping toolkit voice and QC."
---

# HyperFrames bridge

Use HyperFrames for HTML/CSS/SVG/Canvas title cards and layout motion when the user wants that engine, or when a short motion open/close is faster as HTML than as Remotion. Prefer Remotion for product UI, charts, `TerminalSession`, and long multi-scene stories.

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

## Do not

- Do not replace toolkit TTS with a second voice stack unless the user asks.
- Do not skip `copy_lint` on on-screen HTML text.
- Do not invent HyperFrames APIs; follow its installed skills when present.
- Skills install: `npx skills add heygen-com/hyperframes` → `.agents/skills/hyperframes` (and related).
