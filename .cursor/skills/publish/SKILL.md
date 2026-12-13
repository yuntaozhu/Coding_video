---
name: "publish"
description: "Cursor wrapper for Claude Code `/publish` in `agent-video-toolkit`. Use when the user wants: Publish a finished video to YouTube - auto-fills metadata and thumbnail (from /thumbnail) from project.json, then uploads; Shorts via tools/cutdown.py first"
---

# /publish for Cursor

This skill is the Cursor entrypoint equivalent of the Claude Code slash command `/publish`.

## Source of Truth

Before acting, read the original workflow document:

`.claude/commands/publish.md`

Also use these files when relevant:

1. `CLAUDE.md`
2. `_internal/toolkit-registry.json`
3. `docs/cursor.md`
4. `.claude/skills/*` (domain skills stay in place; do not copy them)

## Operating Rules

1. Treat `.claude/commands/publish.md` as the authoritative workflow.
2. Do not rewrite or replace the original Claude resources just to satisfy Cursor.
3. Read domain skills from `.claude/skills/` when they help the task.
4. If the user request maps directly to this command, follow the original command flow in Cursor Agent mode.
5. Run Python tools from the toolkit root with `uv run tools/...`.
6. Shorts: `cutdown.py` first; burn cut-following subs with `--subtitles` (and optional `--logo`). Schedule a private upload with `youtube_upload.py --video-id … --publish-at …` (`docs/youtube-upload.md`).
7. Toolkit release Shorts: `release_short.py` + `docs/releasing.md` (howto `credits` scene).

## Related Toolkit Skills

`acestep`, `blender`, `elevenlabs`, `ffmpeg`, `ideogram4`, `ltx2`, `moviepy`, `parody-short`, `playwright-recording`, `qwen-edit`, `remotion`, `remotion-best-practices`, `runpod`, `synthetic-ui-demo`, `video-design`, `youtube-stats`
