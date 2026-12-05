---
name: "superpowers-bridge"
description: "Remotion Superpowers beside this toolkit: Pexels stock, review-video loop, create-short, optional ElevenLabs/Replicate. Prefer toolkit voice/music/GPU when working inside agent-video-toolkit."
---

# Remotion Superpowers bridge

[remotion-superpowers](https://github.com/DojoCodingLabs/remotion-superpowers) adds stock footage, AI review, short-form presets and a create-video pipeline on top of Remotion official skills. This toolkit already covers voice, music, images, captions and QC with its own tools (often cheaper via Modal/Qwen/ACE-Step).

## Install (done when you ran skills add)

```bash
npx skills add DojoCodingLabs/remotion-superpowers
```

Skills land in `.agents/skills/` (`create-video`, `create-short`, `find-footage`, `review-video`, `add-voiceover`, `add-music`, …). Optional MCP servers and keys are documented in that repo's README (ElevenLabs, Pexels, KIE, TwelveLabs, Replicate).

## Prefer toolkit vs Superpowers

| Job | Prefer |
|-----|--------|
| Toolkit templates, brands, `video_job.py`, Modal/Qwen/FLUX/ACE-Step | This toolkit (`.cursor/skills/video`, `generate-voiceover`, …) |
| Pexels stock search/download into a Remotion `public/` | Superpowers `find-footage` |
| AI watch-render-fix loop on a Remotion project | Superpowers `review-video` (still run `qc.py --render --fix` after) |
| 9:16 hook-first short outside toolkit howto Shorts | Superpowers `create-short` or toolkit `cutdown` / howto Shorts |
| Loudness / still / black-gap QC | Always `uv run tools/qc.py` |

## Loop when mixing

1. Remotion picture via `remotion-bridge` (and Remocn if you need catalog components).
2. Stock or review via Superpowers skills only when the user wants that stack and keys are set.
3. Default audio/images in this repo: toolkit `voiceover.py` / `music.py` / image tools unless the user asks for ElevenLabs Superpowers path.
4. Finish: Remotion render → `uv run tools/qc.py --render <mp4> --fix` → `copy_lint` on public words.

## Do not

- Do not let Superpowers `setup` overwrite toolkit `.env` without asking.
- Do not skip toolkit `qc.py` because `review-video` already ran.
- Do not treat Superpowers `create-video` as a replacement for toolkit project lifecycle in `projects/`.
