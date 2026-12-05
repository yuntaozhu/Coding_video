---
name: "cartcut-bridge"
description: "CartCut layer-based video editor with live MCP for agent edits (undoable). Use for motion polish when OpenMotion/HyperFrames are not the right surface; finish with toolkit qc.py."
---

# CartCut bridge

Lane **2: Studio**. Layer editor with MCP so the agent edits the open project; human undo works.

Upstream: https://github.com/cartesiancs/cartcut (MIT).

## Install

```bash
# Desktop app from CartCut releases / README (required; MCP talks to the open app)
npx skills add cartesiancs/cartcut --skill cartcut-editing
# MCP (stdio; CartCut must be running on http://127.0.0.1:9826/mcp):
npx -y @cartesiancs/cartcut-mcp
```

On this checkout: `.cursor/mcp.json` already lists `cartcut`. Package smoke: `npx -y @cartesiancs/cartcut-mcp --help` works. Open the CartCut desktop app before enabling the MCP; optional `CARTCUT_MCP_TOKEN` / `CARTCUT_MCP_URL` overrides.

Note: as of 2026-12, `npx skills add cartesiancs/cartcut` can fail SKILL.md YAML parse upstream; use the MCP package until that ships clean. Do not vendor the app into this git tree.

## Production loop

1. Open or create a CartCut project with media from `projects/<name>/public/` or exports.
2. Ask the agent (via MCP) for transcript cuts, captions, motion, transitions.
3. Human reviews in the editor; undo if needed.
4. Export MP4 → `uv run tools/qc.py --render <mp4> --fix`.

## Do not

- Do not skip toolkit `copy_lint` on burned text.
- Do not treat CartCut as a substitute for Remotion product-UI templates.
