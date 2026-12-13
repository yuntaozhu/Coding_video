---
name: ltx-coding
description: "AI Coding + LTX production rules for agent-video-toolkit: storyboard contract, prompt compile, still gate, job draft/final, scene_plan bridge, QC, retake, cache, no Comfy graph generation, Remotion for text. Use when building LTX pipelines, storyboards, I2V batches, or improving LTX tooling."
---

# LTX Coding（Cursor）

Read **`docs/ltx-coding.md`** and **`docs/ltx-coding-plan.md`** first. Domain ops stay in `.claude/skills/ltx2/SKILL.md`.

## Agent must

1. Edit versioned **`storyboard.json`** (see `examples/ltx-storyboard/`), not free-form Comfy graphs.
2. Prefer **`brief` fields** + `compile` over hand-written `Shot 1:` lists.
3. Gate stills with `ltx_still_gate` before I2V spend.
4. Run `uv run tools/ltx_storyboard.py validate <board>` before spend.
5. Prefer **still → I2V** over pure T2V; I2V prompts = motion + camera + sound only.
6. Orchestrate with `ltx_job.py run --stage draft|final` (state in `job_state.json`), not multi-agent chat.
7. Export `ltx_to_scene_plan` so `pipeline_gate` can see shots; scaffold with `--def ltx-segment-film`.
8. Preflight clips with `ltx_qc_clip.py` (strip + waveform; `--asr` optional).
9. Fix bad windows with `ltx_retake.py` (`--native` on LTX-2.5; else splice).
10. Structure control: `ltx_layout_export` → `--guide-keyframe` (default) or `--layout-video` (IC-LoRA).
11. Put titles/captions/charts in Remotion or FFmpeg — never ask LTX for readable UI text.
12. `mode: a2v` + `provider: runapi` + `audio_url` for audio-driven clips (`examples/ltx-storyboard/a2v.example.json`).
13. Geometry: `layout_boxes_export remotion` or `from-manim` → `geometry_probe` before compose on `code_motion` scenes.

## Spend / deliverable discipline

- One billed render per shot attempt: `ltx_job` marks `render_submitted` before `ltx2`; do not `--force` a replacement without user OK.
- After download, require a real video file (`lib/ltx/deliverable.py`); empty or non-video = failure.
- Hosted RunAPI (`tools/ltx_runapi.py`, needs `RUNAPI_API_KEY`) only when the user asks; resume `*.task.json` / `--resume-task`, never a second create unless `--force-new`. Use for **A2V** or when Modal is unavailable.
- Separate skill conformance (recipe followed) from task outcome (provider succeeded).

## Agent must not

- Emit 60+ node ComfyUI JSON from scratch
- Orchestrate multi-agent chat to drive renders
- Re-render the whole film when one shot changes (use `--cache` + per-shot outputs / retake)
- Cram multiple compound actions into a 2–3s window
- Burn on-screen text or precise lip-sync ads into LTX
- Skip still gate on I2V batches
- Vendor [runapi-ai/ltx-video](https://github.com/runapi-ai/ltx-video) or shell `runapi` as production runtime

## Prompt shape (Gemma / LTX-2.5)

- One cinematic prose paragraph; no `Shot 1:`, JSON, or markdown lists
- Present tense; one dominant action per shot; physical emotion cues
- Multishot: named transitions (`hard cut`, `match cut`) + restate character look
- Structure → `brief` → `ltx_storyboard.py compile`
- Board/shot `stage`: `draft` | `final`

## Commands

```bash
uv run tools/ltx_still_gate.py --storyboard examples/ltx-storyboard/storyboard.json
uv run tools/ltx_storyboard.py validate examples/ltx-storyboard/storyboard.json
uv run tools/ltx_storyboard.py compile examples/ltx-storyboard/storyboard.json
uv run tools/ltx_to_scene_plan.py --storyboard examples/ltx-storyboard/storyboard.json --project examples/ltx-storyboard --force
uv run tools/ltx_job.py run examples/ltx-storyboard/storyboard.json --out-dir examples/ltx-storyboard/out --stage draft --dry-run
uv run tools/init_pipeline.py --project projects/my-ltx-film --def ltx-segment-film
uv run tools/ltx_qc_clip.py --clip out/clip.mp4
uv run tools/ltx_layout_export.py still --input still.png --out-dir out/layout/s01 --frames 73
uv run tools/ltx2.py --input still.png --prompt "Slow push-in..." --guide-keyframe out/layout/s01/frames/f0036.png:36:0.75 --quality draft --i2v-mode --lint --cache --no-open
uv run tools/ltx_retake.py --input out/clip.mp4 --start 1.0 --end 2.5 --prompt "..." --output out/clip.retake.mp4 --native --dry-run
```

**Redeploy note:** Phase C worker hooks need `modal deploy docker/modal-ltx2/app.py` (and `LTX2_VERSION=2.5` for native retake / IC-LoRA).
