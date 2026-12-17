---
name: "ai-coding-video"
description: "Cursor front door for agent-video-toolkit: pick one of four lanes (Generate, Studio/OpenMotion, Edit footage, Timeline MCP), then run matching bridges and toolkit QC."
---

# AI Coding Video

This skill helps Cursor operate inside `agent-video-toolkit` without modifying the original Claude Code resources.

## Source of Truth

1. `README.md`
2. `CLAUDE.md`
3. `skills/video-toolkit/SKILL.md` (routes table)
4. `_internal/toolkit-registry.json`
5. `.claude/commands/*`
6. `.claude/skills/*`
7. `docs/cursor.md`
8. `docs/cursor-ecosystem.md` (four lanes + OpenMotion class)

## Command Equivalents

Generated command-wrapper skills under `.cursor/skills/` cover:

`brand`, `contribute`, `design`, `generate-voiceover`, `publish`, `record-demo`, `redub`, `scene-review`, `setup`, `skills`, `template`, `thumbnail`, `versions`, `video`, `voice-clone`

## Domain Skills

Read these from `.claude/skills/` (not copied into `.cursor/`):

`acestep`, `blender`, `elevenlabs`, `ffmpeg`, `ideogram4`, `ltx2`, `moviepy`, `parody-short`, `playwright-recording`, `qwen-edit`, `remotion`, `remotion-best-practices`, `runpod`, `synthetic-ui-demo`, `video-design`, `youtube-stats`

## Four production lanes (say which one first)

| Lane | When | Bridge / path |
|------|------|----------------|
| **1 Generate** | No footage; brief → Remotion/Blender/job | `remotion-bridge`, templates, `video_job.py` |
| **2 Studio + templates** | Template remake, CapCut-like hand polish | `openmotion-bridge` (optional); `hyperframes-bridge`; `cartcut-bridge` |
| **3 Edit raw footage** | Talking-head / interview / product reel takes on disk | `video-use-bridge`; reels → `vibe-editing-bridge`; beat-match → `openkatana-bridge` |
| **4 Timeline MCP** | Multitrack human+agent co-edit | `pireel-bridge` (sibling if AGPL) |

Ask once if Studio refine is wanted when the brief is a brand remake or marketing cut.

### Lane 1 extras (pipeline_defs)

Say which def you scaffolded. Doctor fails if this table drifts from `pipeline_defs/*.yaml`.

| Def | Next command | Bridge |
|-----|--------------|--------|
| `teacher-explainer` | `uv run tools/init_pipeline.py --project projects/<name> --def teacher-explainer` | `openmontage-patterns` |
| `clean-explainer` | `uv run tools/init_pipeline.py --project projects/<name> --def clean-explainer` | `openmontage-patterns` |
| `screen-demo` | `uv run tools/init_pipeline.py --project projects/<name> --def screen-demo` | `remotion-bridge` |
| `hybrid` | `uv run tools/init_pipeline.py --project projects/<name> --def hybrid` | `openmontage-patterns` |
| `documentary-stills` | `uv run tools/documentary_pack.py topics --project projects/<name> --apply` | `documentary-bridge` |
| `whiteboard-explainer` | `uv run tools/init_pipeline.py --project projects/<name> --def whiteboard-explainer` | `whiteboard-bridge` |
| `story-film` | `uv run tools/dramatron_scaffold.py init --project projects/<name> --logline "…"` | `dramatron-bridge` |
| `teaching-explainer` | `uv run tools/teaching_scaffold.py from-vo --project projects/<name>` | `teaching-video-bridge` |
| `kids-cartoon-short` | `uv run tools/cartoon_run.py --project projects/<name>` | `cartoon-story-craft` |
| `ltx-segment-film` | `uv run tools/ltx_to_scene_plan.py --storyboard <board> --project projects/<name> --force` | `ltx-coding` |
| `footage-reel` | `uv run tools/init_pipeline.py --project projects/<name> --def footage-reel` | `vibe-editing-bridge` |
| `chaptered-longform` | `uv run tools/init_pipeline.py --project projects/<name> --def chaptered-longform` | `youtube-longform` |

Also: Remotion Studio short loop (`remotion-bridge` + `openmontage-patterns/remotion-iteration-protocol.md`); tag `visual_mode`. Gates: `pipeline_gate.py` + render-review. Shared contract I/O: `lib/production/scene_plan_io.py`. Timing: `uv run tools/sync_timing_anchors.py --project … [--beats]`. Layout: `uv run tools/geometry_probe.py --project …`.

### Upstream toolkit tools (v0.32+, keep on this fork)

| Need | Tool / doc |
|------|------------|
| Release announcement Short from commits | `uv run tools/release_short.py --from vPREV --out projects/<name>` · `docs/releasing.md` · howto `credits` scene |
| Cut-down with burned subs that follow cuts | `uv run tools/cutdown.py … --subtitles video.srt` · optional `--logo` |
| Thumbnail evidence + Ideogram 4.6 / edit | `docs/thumbnails.md` · `/thumbnail` · `ideogram4.py --model 4.6` / `--edit` |
| Schedule an uploaded private video | `youtube_upload.py --video-id ID --publish-at TIME` |
| Modal GPU after v0.32 | `MODAL_PROXY_TOKEN_ID` + `MODAL_PROXY_TOKEN_SECRET` in `.env`; redeploy (`docs/modal-setup.md`) |

### Optional cloud image and lip-sync provider

For a single cloud image job, use `docs/media-provider-images.md` and the
interactive `tools/media_provider_image.py` CLI. Set `MUAPI_API_KEY` and the
required `MEDIA_PROVIDER_MAX_USD` in the user's local environment. The CLI
requires explicit typed confirmation before sharing a prompt or reference for a
quote and again before generation. Do not submit through MCP or a background
process. Outputs are candidates in `asset_manifest.json` until the existing
approval and pipeline gates pass. Cloud lip sync is available only through
`tools/media_provider_image.py lipsync`; it requires source-rights and
subject/voice-consent confirmation plus a separate submit confirmation.
It is not local 3090 inference. Wan2GP, general video generation, and
Antigravity are not included.

## Toolkit stack (always available)

| Layer | Role | Where |
|-------|------|-------|
| Remotion | Editable React motion, UI demos, charts | `templates/`, remotion skills |
| HyperFrames / OpenMotion | HTML motion + optional visual Studio | bridge skills |
| Toolkit tools | Voice, images, music, jobs, brands, QC | `uv run tools/...` |
| FFmpeg | Stitch, trim, loudness into `qc.py --fix` | `.claude/skills/ffmpeg` |

## Quality loop (do not skip)

1. Name the **lane** and word budget (`docs/timing.md`, ~2.4 words/s) before writing scenes.
2. Design: `.claude/skills/video-design/` and `motion-craft.md`.
3. Remotion: Studio short loop (one motion tweak per turn); `scene_plan` with `shot_intent` + `visual_mode` (writers go through `scene_plan_io`).
4. After VO: `uv run tools/sync_timing_anchors.py --project projects/<name> --beats` so sentence anchors + beat contracts exist.
5. Preview (Remotion Studio, OpenMotion Studio, or HyperFrames preview). Read `artifacts/geometry_report.json` before screenshot loops.
6. Voice and music through toolkit tools; duck music under speech.
7. `uv run tools/copy_lint.py` on on-screen text and narration.
8. `uv run tools/geometry_probe.py --project projects/<name>` then `pipeline_gate.py --stage compose` when story/session.
9. `uv run tools/qc.py --project projects/<name>` then render, then `qc.py --render <mp4> --fix`.
10. For gated projects, use `.claude/skills/video-design/render-review.md` on the final loudnorm master and sheet. Findings marked `fixed` need a new render hash (set `prior_render.sha256` to the old one). Pass `pipeline_gate --stage complete`. Never create an empty review before watching.

## Neighbouring open source

Read `.cursor/skills/ai-coding-ecosystem`, `docs/cursor-ecosystem.md`, and machine status in `docs/cursor-ecosystem-install.md`. Install add-ons outside this git tree; keep voice, brands and `qc.py` here.

## Usage Rule

If a user request maps closely to one of the command-wrapper skills above, prefer that skill entrypoint first. Say which **lane** (and engine mix) you chose before writing scenes.
