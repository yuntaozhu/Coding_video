# Installing lane add-ons (outside this git tree)

Bridge skills under `.cursor/skills/*-bridge` tell the agent **when** to use a neighbour project.
Install the actual skills/apps into `.agents/skills/` (gitignored) or a sibling folder under `G:\AICodingVideo\`.

## Status on this machine (2026-12-01)

| Lane | Add-on | Status |
|------|--------|--------|
| 1 | remotion-dev/skills, Remocn, HyperFrames packs | Present in `.agents/skills/` |
| 1 | Dramatron scaffold + `dramatron-bridge` + `story-film` pipeline / `engines` | Installed |
| 1 | screenwriting-skills (`sw-*`) | Installed |
| 1 | storytelling-methods | Installed |
| 1 | Story-Film (suite + screenplay + bibles + shots) | Installed |
| 1 | cinematic-skills (`shot-director`, `still-to-film`) | Installed |
| 1 | DirectorSKILL (`cinematic-director`, 20 style lenses) + `set-lens` | Installed |
| 1 | ai-film-skills `director-agent` (sparse) | Installed |
| 1 | `miyazaki-skill` (animation craft, optional) | Installed |
| 1 | `ai-storyboard-generator` (Beatra for frames) | Installed |
| 1 | `directing-bridge` / `director-lens-bridge` / `teaching-video-bridge` | Installed (toolkit bridges) |
| 1 | manim-skills + `video-production` | Installed |
| 1 | how-to-make-script / formato | Installed |
| 1 | anidoodle / story-to-handdrawn / blender packs | Installed |
| 2 | OpenMotion Cloud MCP | `.cursor/mcp.json` → `https://motion.open-design.ai/mcp` (OAuth in Cursor) |
| 2 | OpenMotion skill | `.agents/skills/openmotion` |
| 2 | OpenMotion sibling | `G:\AICodingVideo\openmotion` (`npm ci` done; local API needs Docker Postgres/Redis; prefer Cloud) |
| 2 | CartCut | MCP `@cartesiancs/cartcut-mcp` + desktop app (skills CLI YAML broken upstream) |
| 3 | video-use | Sibling + `uv sync`; junction `.agents/skills/video-use`; needs `ELEVENLABS_API_KEY` in sibling `.env` |
| 3 | vibe-editing method | In-tree: `tools/vibe_edit.py`, `vibe-editing-bridge`, `pipeline_defs/footage-reel.yaml`, `examples/vibe-edl/` (no clone required) |
| 3 | OpenKatana | Sibling + Python 3.12 venv; `doctor` ready; skill `.agents/skills/openkatana-video`; MCP `openkatana` wired |
| 4 | pireel-agent | `.agents/skills/pireel` |
| 4 | OpenChatCut (AGPL sibling) | `G:\AICodingVideo\OpenChatCut`; MCP `openchatcut` → `http://localhost:5199/api/external-mcp/mcp` when app is up; bridge `openchatcut-bridge` |

Local MCP file: copy `.cursor/mcp.json.example` → `.cursor/mcp.json` (gitignored). Reload Cursor MCP after editing; authorize OpenMotion once.

## Readiness smoke (this machine)

One command:

```bash
uv run tools/cursor_ecosystem_doctor.py
# uv run tools/cursor_ecosystem_doctor.py --json
```

| Check | How | Expected |
|-------|-----|----------|
| All required lanes | `cursor_ecosystem_doctor.py` | exit 0 |
| Toolkit MCP extra | `uv run --extra mcp python -c "import mcp"` | ok |
| OpenKatana | `OpenKatana\.venv\Scripts\python.exe -m openkatana doctor` | `ready_to_render: true` |
| HyperFrames CLI | `npx hyperframes --version` | `0.10.4`+ |
| CartCut MCP package | `npx -y @cartesiancs/cartcut-mcp --help` | prints stdio usage (app must be open to use) |
| video-use | fill `ELEVENLABS_API_KEY` in sibling `.env` when editing | optional until first cut |
| vibe_edit | `uv run tools/vibe_edit.py --help` | subcommands listed |
| FFmpeg | `ffmpeg -version` | on PATH |

## Suggested installs (if missing)

```bash
# Lane 1
npx skills add remotion-dev/skills
npx skills add Remocn/remocn
npx skills add jtydhr88/screenwriting-skills -y --agent cursor
npx skills add UnderleveledBuilder/awesome-story-skills -y --agent cursor
npx skills add https://github.com/badgids/Story-Film-Skills.git --skill story-film-suite --skill write-screenplay --skill revise-screenplay --skill write-story --skill beat-sheet --skill character-bible --skill world-bible --skill visual-bible --skill shot-design --skill storyboard-prompts --skill shooting-script --skill director-book --skill continuity-check --skill adapt-screenplay --skill story-architecture -y --agent cursor
git clone --depth 1 https://github.com/AustinZ21/cinematic-skills.git scratch/cinematic-skills
# copy scratch/cinematic-skills/skills/* → .agents/skills/
git clone --depth 1 https://github.com/wuwangzhang1216/DirectorSKILL.git scratch/DirectorSKILL
# copy → .agents/skills/cinematic-director/
# optional sparse: 62656456/ai-film-skills skills/director-agent → .agents/skills/director-agent/
npx skills add beatra-ai/ai-storyboard-generator-skill -y --agent cursor
npx skills add iart-ai/manim-skills -y --agent cursor
npx skills add speechlab0210/video-production-skill -y --agent cursor
git clone --depth 1 https://github.com/XucroYuri/how-to-make-script.git .agents/skills/how-to-make-script
npx skills add Vincentwei1021/video-shotcraft -y --agent cursor
npx skills add gnipbao/story-to-handdrawn-video -y --agent cursor
npx skills add alexgreensh/anidoodle -y --agent cursor
# 3D: blender-skills-bridge · teaching: teaching-video-bridge · directing: directing-bridge · lenses: director-lens-bridge

# Lane 2: Cloud MCP (default)
# openmotion.url = https://motion.open-design.ai/mcp

# Lane 3
git clone --depth 1 https://github.com/browser-use/video-use.git ../video-use
cd ../video-use && uv sync
git clone --depth 1 https://github.com/rk0neki/OpenKatana.git ../OpenKatana
cd ../OpenKatana && uv sync --python 3.12 --extra text --extra vision --extra mcp

# Lane 4
npx skills add pireel/pireel-agent

# YouTube documentary / whiteboard routes (optional)
uv sync --extra whisper
npx skills add kairo-labs-ai/vintage-documentary   # HyperFrames evidence board
# Optional stroke SaaS: copy speedpainter block from .cursor/mcp.json.example
# into .cursor/mcp.json (or Ankon with X-Ankon-Api-Key). Prefer toolkit
# whiteboard-explainer / Manim for brand control — see
# docs/reference-cases/youtube-documentary-and-whiteboard.md
```

Walkthrough checklist (no film): `examples/cursor-lane-smoke/README.md`. OpenKatana MCP sample project: `G:\AICodingVideo\OpenKatana\projects\cursor-lane-smoke`.

Then open this toolkit in Cursor and name the **lane** in the brief. Finish every path with:

```bash
uv run tools/qc.py --render <mp4> --fix
```
