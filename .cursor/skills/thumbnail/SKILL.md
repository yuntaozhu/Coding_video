---
name: "thumbnail"
description: "Cursor wrapper for Claude Code `/thumbnail` in `agent-video-toolkit`. Use when the user wants: Generate a 1280x720 YouTube thumbnail for a project - hook phrase + brand colours as an Ideogram 4 JSON caption, text checked, written to out/thumbnail.png for /publish"
---

# /thumbnail for Cursor

This skill is the Cursor entrypoint equivalent of the Claude Code slash command `/thumbnail`.

## Source of Truth

Before acting, read the original workflow document:

`.claude/commands/thumbnail.md`

Also use these files when relevant:

1. `CLAUDE.md`
2. `_internal/toolkit-registry.json`
3. `docs/cursor.md`
4. `.claude/skills/*` (domain skills stay in place; do not copy them)

## Operating Rules

1. Treat `.claude/commands/thumbnail.md` as the authoritative workflow.
2. Do not rewrite or replace the original Claude resources just to satisfy Cursor.
3. Read domain skills from `.claude/skills/` when they help the task.
4. If the user request maps directly to this command, follow the original command flow in Cursor Agent mode.
5. Run Python tools from the toolkit root with `uv run tools/...`.

## Related Toolkit Skills

`acestep`, `blender`, `elevenlabs`, `ffmpeg`, `ideogram4`, `ltx2`, `moviepy`, `parody-short`, `playwright-recording`, `qwen-edit`, `remotion`, `remotion-best-practices`, `runpod`, `synthetic-ui-demo`, `video-design`, `youtube-stats`
