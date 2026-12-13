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
2. Optional toolkit inventory (ffprobe + sparse frames):  
   `uv run tools/vibe_edit.py inventory --project projects/<name>`
3. Read `.agents/skills/video-use/SKILL.md` and run helpers under `helpers/` (sibling venv):

```bash
# from the video-use repo (paths relative to that checkout)
.venv/Scripts/python helpers/transcribe_batch.py <videos_dir>
.venv/Scripts/python helpers/pack_transcripts.py --edit-dir <videos_dir>/edit
# decision points only — never a full-frame scan loop:
.venv/Scripts/python helpers/timeline_view.py <video> <start> <end>
```

Primary reading view is `edit/takes_packed.md` (~phrase lines), not raw JSON and not every frame.
4. Expect outputs under `<videos_dir>/edit/` (e.g. `final.mp4`).
5. Self-eval the **composited** master (cut frames + waveform), not only the sources. Cap ~3 fix passes:

```bash
uv run tools/vibe_edit.py self-eval --video <edit>/final.mp4 --project projects/<name>
```

6. Copy master into `projects/<name>/out/` when this toolkit owns publish.
7. `uv run tools/qc.py --render projects/<name>/out/final.mp4 --fix` (see `docs/qc.md` § Footage edit self-eval).

## Related (same lane)

- Product / UI / multi-cam **reel** (not interview filler): `vibe-editing-bridge` + `docs/vibe-editing.md` + `tools/vibe_edit.py`.
- Parallel overlay slots (HyperFrames / Remotion / PIL / Manim): copy `.cursor/skills/vibe-editing-bridge/animation-slot-brief.md` into each Cursor Task; spawn N at once.
- Beat-matched code timeline: `openkatana-bridge`.

## Do not

- Do not feed full-frame dumps to the LLM when video-use's transcript view exists.
- Do not replace toolkit loudness gate; always end in `qc.py --fix` for toolkit publishes.
