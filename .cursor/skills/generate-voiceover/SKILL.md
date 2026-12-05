---
name: "generate-voiceover"
description: "Cursor wrapper for Claude Code `/generate-voiceover` in `agent-video-toolkit`. Use when the user wants: Generate TTS voiceover using ElevenLabs or Qwen3-TTS, with optional burned captions"
---

# /generate-voiceover for Cursor

This skill is the Cursor entrypoint equivalent of the Claude Code slash command `/generate-voiceover`.

## Source of Truth

Before acting, read the original workflow document:

`.claude/commands/generate-voiceover.md`

Also use these files when relevant:

1. `CLAUDE.md`
2. `_internal/toolkit-registry.json`
3. `docs/cursor.md`
4. `.claude/skills/*` (domain skills stay in place; do not copy them)

## Operating Rules

1. Treat `.claude/commands/generate-voiceover.md` as the authoritative workflow.
2. Do not rewrite or replace the original Claude resources just to satisfy Cursor.
3. Read domain skills from `.claude/skills/` when they help the task.
4. If the user request maps directly to this command, follow the original command flow in Cursor Agent mode.
5. Run Python tools from the toolkit root with `uv run tools/...`.

## Story film / Dramatron

If the project used `dramatron_scaffold`, prefer per-scene files from:

```bash
uv run tools/dramatron_scaffold.py audio-scenes --project projects/<name>
uv run tools/copy_lint.py projects/<name>/public/audio/scenes/*.txt
uv run tools/voiceover.py --scene-dir projects/<name>/public/audio/scenes --json
uv run tools/dramatron_scaffold.py sync-vo --project projects/<name>
```

Stems `s1.txt` → `s1.mp3`. `sync-vo` writes measured durations into `scene_plan` / `shot_list`.
(`export --voiceover` also writes `audio-scenes` unless `--no-audio-scenes`.)

## Related Toolkit Skills

`acestep`, `blender`, `elevenlabs`, `ffmpeg`, `ideogram4`, `ltx2`, `moviepy`, `parody-short`, `playwright-recording`, `qwen-edit`, `remotion`, `remotion-best-practices`, `runpod`, `synthetic-ui-demo`, `video-design`, `youtube-stats`, `dramatron-bridge`
