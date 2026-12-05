---
name: "pireel-bridge"
description: "Pireel Studio + agent skill/MCP for canvas-timeline co-edit and export to MP4/Premiere/Resolve. AGPL studio stays sibling-only; finish with toolkit qc.py."
---

# Pireel bridge

Lane **4: Timeline MCP**. Use when the user wants canvas + multitrack co-edit, captions, B-roll, or NLE export.

Upstream: https://github.com/pireel/pireel (AGPL), agent https://github.com/pireel/pireel-agent (Apache).
Related AGPL timeline (sibling only): https://github.com/0xsline/OpenChatCut. On this machine: `G:\AICodingVideo\OpenChatCut`.

## Install (sibling / user skills; never vendor AGPL into this repo)

```bash
npx skills add pireel/pireel-agent
# MCP (hosted or local per their README), e.g.:
# claude mcp add --transport http pireel https://pireel.com/api/studio/mcp
# Optional reference clone (outside this git tree):
git clone --depth 1 https://github.com/0xsline/OpenChatCut.git ../OpenChatCut
```

On this checkout: `.agents/skills/pireel`. MCP URL already in `.cursor/mcp.json` → `https://pireel.com/api/studio/mcp` (authorize / open Studio as their docs require).

## Production loop

1. Import footage or toolkit renders into Pireel.
2. Agent edits via MCP while Studio is open; human keeps final cut.
3. Export MP4 (or PR/Resolve timeline if needed).
4. For channel publish from this toolkit: `uv run tools/qc.py --render <mp4> --fix` then `/publish`.

## Do not

- Do not clone Pireel into `agent-video-toolkit/`.
- Do not bypass `copy_lint` / `qc.py` for toolkit-owned releases.
