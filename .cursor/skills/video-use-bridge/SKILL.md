---
name: "video-use-bridge"
description: "browser-use/video-use: transcript-driven raw footage edit (filler cuts, grade, captions, self-eval). Use for talking-head/interview takes; finish with toolkit qc.py."
---

# video-use bridge

Lane **3: Edit raw footage**. The agent reads packed transcripts and sparse filmstrips, not every frame.

Upstream: https://github.com/browser-use/video-use (MIT).

## Install (sibling clone)

On this machine:

- Repo: `G:\AICodingVideo\video-use` (`.venv` via `uv sync`)
- Cursor skill junction: `.agents/skills/video-use` → that repo
- FFmpeg: present on PATH
- `.env`: seed from `.env.example`; set `ELEVENLABS_API_KEY` for Scribe before first edit

```bash
git clone https://github.com/browser-use/video-use.git ../video-use
cd ../video-use && uv sync
# Register skill (Windows junction to agent skills dir) — done here under .agents/skills/video-use
```

## Production loop

1. Drop raw takes in a footage folder (or `projects/<name>/raw/`).
2. Read `.agents/skills/video-use/SKILL.md` and run helpers under `helpers/`.
3. Expect outputs under `<videos_dir>/edit/` (e.g. `final.mp4`).
4. Copy master into `projects/<name>/out/` when this toolkit owns publish.
5. `uv run tools/qc.py --render projects/<name>/out/final.mp4 --fix`.

## Do not

- Do not feed full-frame dumps to the LLM when video-use's transcript view exists.
- Do not replace toolkit loudness gate; always end in `qc.py --fix` for toolkit publishes.
