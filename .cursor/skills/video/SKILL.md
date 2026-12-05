---
name: "video"
description: "Cursor wrapper for Claude Code `/video` in `agent-video-toolkit`. Use when the user wants: Video projects - list, resume, or create new"
---

# /video for Cursor

This skill is the Cursor entrypoint equivalent of the Claude Code slash command `/video`.

## Source of Truth

Before acting, read the original workflow document:

`.claude/commands/video.md`

Also use these files when relevant:

1. `CLAUDE.md`
2. `_internal/toolkit-registry.json`
3. `docs/cursor.md`
4. `.claude/skills/*` (domain skills stay in place; do not copy them)

## Operating Rules

1. Treat `.claude/commands/video.md` as the authoritative workflow.
2. Do not rewrite or replace the original Claude resources just to satisfy Cursor.
3. Read domain skills from `.claude/skills/` when they help the task.
4. If the user request maps directly to this command, follow the original command flow in Cursor Agent mode.
5. Run Python tools from the toolkit root with `uv run tools/...`.

## Related Toolkit Skills

`acestep`, `blender`, `elevenlabs`, `ffmpeg`, `ideogram4`, `ltx2`, `moviepy`, `parody-short`, `playwright-recording`, `qwen-edit`, `remotion`, `remotion-best-practices`, `runpod`, `synthetic-ui-demo`, `video-design`, `youtube-stats`, `openmontage-patterns`, `documentary-bridge`, `whiteboard-bridge`, `dramatron-bridge`, `directing-bridge`, `screenwriting-bridge`, `teaching-video-bridge`
