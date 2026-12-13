---
name: video-timing
description: Narration pace, word budgets, cue sync, TTS drift, and audio-anchored timelines for toolkit videos.
---

# Video timing

Read **`docs/timing.md`** before writing a script or changing scene durations. It is the source of truth.

## Hard rules

- Voiceover drives timing (~2.4 words/s standard; see timing.md tiers).
- Budget narration **before** generating audio; hold on-screen lines 0.5s + 0.3s/word (`motion-craft.md`).
- After TTS: `uv run tools/sync_timing.py --apply` (and sentence anchors via `sync_timing_anchors.py` when used).
- Remotion media: `OffthreadVideo` / `Audio`, never raw HTML `<video>`.
- Manim / charts: land each beat on a narration cue (`Voice().cue(...)` or Remotion `cue()`).

## Checklist

1. Word budget per scene vs type (title / demo / summary).
2. Generate VO → measure duration → sync config.
3. Preview; fix drift >1.5s before render (or use sentence anchors).
4. `uv run tools/qc.py --project …` then render, then `qc.py --render … --fix`.
