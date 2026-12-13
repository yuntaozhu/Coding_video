---
name: "ai-coding-ecosystem"
description: "Four-lane catalogue of open-source AI Coding video projects (Generate, OpenMotion Studio, footage edit, Timeline MCP) and when to plug them into agent-video-toolkit under Cursor."
---

# AI Coding ecosystem

Full tables: `docs/cursor-ecosystem.md`. Inspiration:
[tentenco/awesome-video-agent-skills](https://github.com/tentenco/awesome-video-agent-skills),
[agentcut.dev/ai-video-editors](https://agentcut.dev/ai-video-editors/).

## Default (this toolkit)

Remotion templates, `video_job.py`, brands, voice/image/music tools, Playwright, Blender/Manim optional, FFmpeg + `qc.py`.

## Four lanes (pick one first)

| Lane | Need | Project | Cursor bridge |
|------|------|---------|---------------|
| 1 Generate | Brief → code film | remotion-dev/skills + Remocn | `remotion-bridge`, `remocn-bridge`; Studio short loop + `visual_mode` |
| 1 Generate | Documentary stills / whiteboard | toolkit templates + pack tools | `documentary-bridge`, `whiteboard-bridge` |
| 2 Studio + templates | CapCut-like polish, template remake | [OpenMotion](https://motion.open-design.ai/) Cloud MCP | `openmotion-bridge` |
| 2 Studio | HTML title / layout motion | heygen-com/hyperframes | `hyperframes-bridge` |
| 2 Studio | Layer editor + live MCP | cartesiancs/cartcut | `cartcut-bridge` |
| 3 Edit footage | Talking-head filler cuts | `G:\AICodingVideo\video-use` | `video-use-bridge` |
| 3 Edit footage | Product/UI reel (EDL → normalize → self-eval) | method from davidcervinka/vibe-editing | `vibe-editing-bridge` + `tools/vibe_edit.py` |
| 3 Edit footage | Code timeline / reference cadence | `G:\AICodingVideo\OpenKatana` (+ MCP) | `openkatana-bridge` |
| 4 Timeline MCP | Canvas + PR/Resolve export | pireel/pireel-agent | `pireel-bridge` (hosted) |
| 4 Timeline MCP | Local-first ChatCut-style | OpenChatCut sibling | `openchatcut-bridge` (AGPL) |
| 1 Generate | Stock + Remotion review loop | remotion-superpowers | `superpowers-bridge` (keep toolkit TTS) |
| 1 Generate | Edit router / platform export | agents-video-editing-skills | `editing-bridge` |
| 1 Generate | Feature film / animation | Dramatron → craft → optional director lens → shot-director → engines → VO | `dramatron-bridge` → `director-lens-bridge` → `directing-bridge` → picture bridges |
| 1 Generate | Teaching / Manim explainer | `--def teaching-explainer` + manim-skills + toolkit VO | `teaching-video-bridge` |
| 1 Generate | Blender modelling, rigging, export QA | EL4CTEO + arjun988 blender-skills | `blender-skills-bridge` |
| 1 Generate | Illustrated / doodle | story-to-handdrawn / anidoodle | `handdrawn-bridge` |
| 1 Generate | Product-page promo | video-shotcraft | `shotcraft-bridge` |
| Gates | Stage gates + slideshow/promise CLI | OpenMontage-adapted | `openmontage-patterns` + `tools/pipeline_gate.py` |

## Rules

1. Prefer toolkit routes from `skills/video-toolkit/SKILL.md` before installing anything.
2. Install third-party skills in `.agents/` (gitignored) or a sibling folder. Do not vendor unrelated trees here.
3. Do not swap toolkit TTS/music/cloud GPU for a second stack unless the user asks.
4. Mixed outputs: FFmpeg concat or Remotion `OffthreadVideo`, then `uv run tools/qc.py --render <mp4> --fix`.
5. Public words: `uv run tools/copy_lint.py`.
6. AGPL apps (OpenChatCut, Pireel studio) stay outside this git tree. OpenMontage governance is adapted in `lib/production/` (optional `_vendor/OpenMontage` gitignored for non-commercial reference).
7. Do not set `phase: complete` until `uv run tools/pipeline_gate.py --project projects/<name> --stage complete` passes.
8. Machine readiness: `uv run tools/cursor_ecosystem_doctor.py` (see `docs/cursor-ecosystem-install.md`).
