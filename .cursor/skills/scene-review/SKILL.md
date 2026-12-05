---
name: "scene-review"
description: "Cursor wrapper for Claude Code `/scene-review` in `agent-video-toolkit`. Use when the user wants: Scene-by-scene review in Remotion Studio before voiceover"
---

# /scene-review for Cursor

This skill is the Cursor entrypoint equivalent of the Claude Code slash command `/scene-review`.

## Source of Truth

Before acting, read the original workflow document:

`.claude/commands/scene-review.md`

Also use these files when relevant:

1. `CLAUDE.md`
2. `_internal/toolkit-registry.json`
3. `docs/cursor.md`
4. `.claude/skills/*` (domain skills stay in place; do not copy them)

## Operating Rules

1. Treat `.claude/commands/scene-review.md` as the authoritative workflow.
2. Do not rewrite or replace the original Claude resources just to satisfy Cursor.
3. Read domain skills from `.claude/skills/` when they help the task.
4. If the user request maps directly to this command, follow the original command flow in Cursor Agent mode.
5. Run Python tools from the toolkit root with `uv run tools/...`.

## Related Toolkit Skills

`acestep`, `blender`, `elevenlabs`, `ffmpeg`, `ideogram4`, `ltx2`, `moviepy`, `parody-short`, `playwright-recording`, `qwen-edit`, `remotion`, `remotion-bridge`, `remotion-best-practices`, `openmontage-patterns`, `runpod`, `synthetic-ui-demo`, `video-design`, `youtube-stats`

Also read: `.cursor/skills/openmontage-patterns/remotion-iteration-protocol.md`
