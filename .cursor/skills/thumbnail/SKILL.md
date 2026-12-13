---
name: "thumbnail"
description: "Cursor wrapper for Claude Code `/thumbnail` in `agent-video-toolkit`. Prefer a frame of the render as the picture, hook phrase + brand colours, Ideogram 4/4.6 JSON caption or --edit; see docs/thumbnails.md."
---

# /thumbnail for Cursor

This skill is the Cursor entrypoint equivalent of the Claude Code slash command `/thumbnail`.

## Source of Truth

Before acting, read:

1. `docs/thumbnails.md` (evidence order: show the result, name the tool, differ from the last one)
2. `.claude/commands/thumbnail.md`
3. `.claude/skills/ideogram4/` (`--model 4.6`, `--edit` Precise Edit)

Also use when relevant: `CLAUDE.md`, `_internal/toolkit-registry.json`, `docs/cursor.md`.

## Operating Rules

1. Treat `.claude/commands/thumbnail.md` as the authoritative workflow.
2. Do not rewrite or replace the original Claude resources just to satisfy Cursor.
3. Read domain skills from `.claude/skills/` when they help the task.
4. If the user request maps directly to this command, follow the original command flow in Cursor Agent mode.
5. Run Python tools from the toolkit root with `uv run tools/...`.

## Related Toolkit Skills

`acestep`, `blender`, `elevenlabs`, `ffmpeg`, `ideogram4`, `ltx2`, `moviepy`, `parody-short`, `playwright-recording`, `qwen-edit`, `remotion`, `remotion-best-practices`, `runpod`, `synthetic-ui-demo`, `video-design`, `youtube-stats`
