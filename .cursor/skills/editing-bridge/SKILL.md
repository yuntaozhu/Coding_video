---
name: "editing-bridge"
description: "agents-video-editing-skills beside this toolkit: FFmpeg playbooks, platform export, captions, vertical shorts, video QA. Prefer toolkit qc.py and ffmpeg skill for loudness and Remotion prep."
---

# Video editing skills bridge

[agents-video-editing-skills](https://github.com/iamaanahmad/agents-video-editing-skills) is a portable skill pack (router, planning, FFmpeg, captions, voiceover, platform export, QA). This toolkit already ships `.claude/skills/ffmpeg`, `docs/captions.md`, `docs/repurposing.md` and `tools/qc.py`.

## Install

```bash
npx skills add iamaanahmad/agents-video-editing-skills
```

Or their `scripts/install.py` for multi-agent paths. Skills land under `.agents/skills/` when using the skills CLI.

## Prefer toolkit vs editing pack

| Job | Prefer |
|-----|--------|
| Loudness, still/black gaps, project QC | `uv run tools/qc.py` |
| Remotion-oriented FFmpeg (GIF→MP4, even dims) | `.claude/skills/ffmpeg` |
| Platform export matrix / probe helpers | Editing pack `platform-export`, `video-qa` |
| Vertical cut-downs of toolkit renders | Toolkit `cutdown.py` / howto Shorts first; pack `vertical-shorts` as extra |
| Generic FFmpeg trim/join recipes | Either; keep Remotion-compatible flags from toolkit skill |

## Loop

1. Picture from Remotion / HyperFrames / toolkit job.
2. Use editing-pack skills only for gaps (export presets, extra QA probes).
3. Always end with `uv run tools/qc.py --render <mp4> --fix` and `copy_lint` on public words.
