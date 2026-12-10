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
| **3 Edit raw footage** | Talking-head / interview takes on disk | `video-use-bridge`; beat-match → `openkatana-bridge` |
| **4 Timeline MCP** | Multitrack human+agent co-edit | `pireel-bridge` (sibling if AGPL) |

Ask once if Studio refine is wanted when the brief is a brand remake or marketing cut.

### Lane 1 extras (recent)

| Brief | Path |
|-------|------|
| Remotion promo with NL / Studio iteration | `remotion-bridge` + `openmontage-patterns/remotion-iteration-protocol.md`; tag `visual_mode` |
| Faceless documentary stills | `documentary-bridge` + `documentary_pack.py` |
| Whiteboard / kinetic diagram | `whiteboard-bridge` |
| Stage gates and final render review | `openmontage-patterns` + `pipeline_gate.py` + `.claude/skills/video-design/render-review.md` |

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
3. Remotion: Studio short loop (one motion tweak per turn); `scene_plan` with `shot_intent` + `visual_mode`.
4. Preview (Remotion Studio, OpenMotion Studio, or HyperFrames preview).
5. Voice and music through toolkit tools; duck music under speech.
6. `uv run tools/copy_lint.py` on on-screen text and narration.
7. `uv run tools/pipeline_gate.py --project projects/<name> --stage compose` when story/session.
8. `uv run tools/qc.py --project projects/<name>` then render, then `qc.py --render <mp4> --fix`.
9. For gated projects, use `.claude/skills/video-design/render-review.md` on the final loudnorm master and sheet. Record timecoded findings only after real inspection, fix and recheck them, then record the exact render hash and pass `pipeline_gate --stage complete`. Never create an empty review before watching.

## Neighbouring open source

Read `.cursor/skills/ai-coding-ecosystem`, `docs/cursor-ecosystem.md`, and machine status in `docs/cursor-ecosystem-install.md`. Install add-ons outside this git tree; keep voice, brands and `qc.py` here.

## Usage Rule

If a user request maps closely to one of the command-wrapper skills above, prefer that skill entrypoint first. Say which **lane** (and engine mix) you chose before writing scenes.
