---
name: "openkatana-bridge"
description: "OpenKatana code-driven editing engine (CLI/MCP): music sync, reference cadence, timeline JSON. Use after or beside raw-footage cleanup; finish with toolkit qc.py."
---

# OpenKatana bridge

Lane **3: Edit raw footage** (code timeline). Use for beat-matched edits, reference-reel cadence, typography-on-footage.

Upstream: https://github.com/rk0neki/OpenKatana (Apache-2.0).

## Install

On this machine:

- Repo: `G:\AICodingVideo\OpenKatana`
- Venv: `uv sync --python 3.12 --extra text --extra vision --extra mcp` (done; `doctor` → `ready_to_render: true`)
- Skill: `.agents/skills/openkatana-video`
- MCP: `.cursor/mcp.json` → `openkatana` stdio (`python -m openkatana mcp --workspace …/OpenKatana/projects`)
- Sample project: `G:\AICodingVideo\OpenKatana\projects\cursor-lane-smoke`
- CLI: `G:\AICodingVideo\OpenKatana\.venv\Scripts\python.exe -m openkatana`

```bash
git clone https://github.com/rk0neki/OpenKatana.git ../OpenKatana
cd ../OpenKatana
uv sync --python 3.12 --extra text --extra vision --extra mcp
.venv\Scripts\python.exe -m openkatana doctor
```

## Production loop

1. Point OpenKatana at photos/footage/music under a project in `OpenKatana/projects/` or `projects/<name>/`.
2. Prefer `analyze_reference` when matching a reference edit's rhythm.
3. Drive CLI or MCP; keep an editable timeline on disk.
4. Export → from toolkit root: `uv run tools/qc.py --render <mp4> --fix`.

## Do not

- Do not vendor OpenKatana into this monorepo.
- Do not skip QC for channel masters.
