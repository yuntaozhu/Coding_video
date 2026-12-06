---
name: "openmotion-bridge"
description: "OpenMotion (Claude Motion / CapCut open alternative): Cloud MCP + Studio templates. Use for reference remakes and CapCut-like refine; finish with toolkit qc.py."
---

# OpenMotion bridge

Lane **2: Studio + templates**. Use this optional editor when the user wants a template library, a reference-video remake with their brand, or human CapCut-like Studio polish while keeping an editable project. For a standard authored code video, use Remotion instead.

Upstream: https://github.com/nexu-io/openmotion (Apache-2.0). Studio: https://motion.open-design.ai/

## Connect (default: Cloud MCP)

Do **not** treat a local `npm start` as the default path. Current OpenMotion agents connect over Streamable HTTP MCP with OAuth:

- MCP: `https://motion.open-design.ai/mcp`
- Cursor entry: `.cursor/mcp.json` → `openmotion.url` (see `.cursor/mcp.json.example`)
- After adding, authorize in Cursor MCP settings (OAuth). PAT `om_pat_*` only if the host has no OAuth.

Optional Skill: `npx skills add nexu-io/openmotion --skill openmotion` (workflows also come from MCP resources).

## Local sibling (optional reference / self-host)

A shallow clone may live at `G:\AICodingVideo\openmotion` (`npm ci` done here). Bare `npm start` needs Postgres + Redis (+ S3) via `deploy/docker-compose.yml`. Use that only when the user asks to self-host. Prefer Cloud MCP for day-to-day Lane 2 work.

```bash
git clone --depth 1 https://github.com/nexu-io/openmotion.git ../openmotion
cd ../openmotion && npm ci
# self-host only: docker compose -f deploy/docker-compose.yml up -d
```

## Production loop

1. Map brief → OpenMotion template or reference URL; write or adapt **Motion.md** (shot order, seconds, transitions, on-screen lines). Projects here may keep `MOTION.md` beside `PLAN.md`.
2. Use Cloud MCP tools (`openmotion_list_templates`, `openmotion_create_project`, …) or Studio UI; generate missing media with toolkit tools when possible (`ideogram4.py`, `voiceover.py --provider doubao|qwen3|…`, music tools) so brands stay consistent.
3. Refine in OpenMotion Studio (timeline, captions, swaps).
4. Export MP4; copy into `projects/<name>/out/` if this toolkit owns publish.
5. `uv run tools/qc.py --render <mp4> --fix` and `copy_lint` on public words.

For runtime locking, preserving toolkit brand/voice/timing, mixed-engine FFmpeg concat, and the final render-review
gate, follow `.cursor/skills/render-layers/SKILL.md`. OpenMotion MCP configuration does not prove that OAuth or the
cloud service is reachable; the local ecosystem doctor checks configuration only.

## Do not

- Do not replace toolkit TTS/brands with OpenMotion's default media stack unless the user asks.
- Do not copy the OpenMotion repo into this monorepo.
- Do not skip QC after Studio export.
- Do not push a broken local stdio MCP that shadows Cloud MCP.
