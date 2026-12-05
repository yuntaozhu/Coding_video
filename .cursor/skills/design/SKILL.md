---
name: "design"
description: "Cursor wrapper for Claude Code `/design` in `agent-video-toolkit`. Use when the user wants: Set a video's design direction (design.md) from a design source, refine a scene, or critique the render"
---

# /design for Cursor

This skill is the Cursor entrypoint equivalent of the Claude Code slash command `/design`.

## Source of Truth

Before acting, read the original workflow document:

`.claude/commands/design.md`

Also use these files when relevant:

1. `CLAUDE.md`
2. `_internal/toolkit-registry.json`
3. `docs/cursor.md`
4. `.claude/skills/*` (domain skills stay in place; do not copy them)

## Operating Rules

1. Treat `.claude/commands/design.md` as the authoritative workflow.
2. Do not rewrite or replace the original Claude resources just to satisfy Cursor.
3. Read domain skills from `.claude/skills/` when they help the task.
4. If the user request maps directly to this command, follow the original command flow in Cursor Agent mode.
5. Run Python tools from the toolkit root with `uv run tools/...`.

## Related Toolkit Skills

`acestep`, `blender`, `elevenlabs`, `ffmpeg`, `ideogram4`, `ltx2`, `moviepy`, `parody-short`, `playwright-recording`, `qwen-edit`, `remotion`, `remotion-best-practices`, `runpod`, `synthetic-ui-demo`, `video-design`, `youtube-stats`
