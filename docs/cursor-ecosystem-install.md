# Installing lane add-ons (outside this git tree)

Bridge skills under `.cursor/skills/*-bridge` tell the agent **when** to use a neighbour project.
Install the actual skills/apps into `.agents/skills/` (gitignored) or a sibling folder under `G:\AICodingVideo\`.

## Status on this machine (2026-12-01)

| Lane | Add-on | Status |
|------|--------|--------|
| 1 | remotion-dev/skills, Remocn, HyperFrames packs | Present in `.agents/skills/` |
| 1 | screenwriting-skills (`sw-*`) | Installed |
| 1 | storytelling-methods (awesome-story-skills) | Installed |
| 1 | screen-creative-skills (`drama-*` / `story-*`) | Installed |
| 1 | shuohao-skills (`novel-*`) | Installed |
| 1 | how-to-make-script | Installed (git clone → `.agents/skills/`) |
| 1 | short-drama (0xsline) | Installed (git clone → `.agents/skills/`) |
| 1 | video-shotcraft | Installed |
| 1 | anidoodle | Installed |
| 1 | story-to-handdrawn-video | Installed |
| 2 | OpenMotion Cloud MCP | `.cursor/mcp.json` → `https://motion.open-design.ai/mcp` (OAuth in Cursor) |
| 2 | OpenMotion skill | `.agents/skills/openmotion` |
| 2 | OpenMotion sibling | `G:\AICodingVideo\openmotion` (`npm ci` done; local API needs Docker Postgres/Redis; prefer Cloud) |
| 2 | CartCut | MCP `@cartesiancs/cartcut-mcp` + desktop app (skills CLI YAML broken upstream) |
| 3 | video-use | Sibling + `uv sync`; junction `.agents/skills/video-use`; needs `ELEVENLABS_API_KEY` in sibling `.env` |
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
| FFmpeg | `ffmpeg -version` | on PATH |

## Suggested installs (if missing)

```bash
# Lane 1
npx skills add remotion-dev/skills
npx skills add Remocn/remocn
npx skills add jtydhr88/screenwriting-skills -y --agent cursor
npx skills add UnderleveledBuilder/awesome-story-skills -y --agent cursor
npx skills add vangong1999/screen-creative-skills -y --agent cursor
npx skills add eternityspring/shuohao-skills -y --agent cursor
git clone --depth 1 https://github.com/XucroYuri/how-to-make-script.git .agents/skills/how-to-make-script
git clone --depth 1 https://github.com/0xsline/short-drama.git .agents/skills/short-drama
npx skills add Vincentwei1021/video-shotcraft -y --agent cursor
npx skills add gnipbao/story-to-handdrawn-video -y --agent cursor
npx skills add alexgreensh/anidoodle -y --agent cursor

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
